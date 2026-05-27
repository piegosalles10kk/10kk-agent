import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Optional

import asyncssh
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.remote_ops.models import RemoteHost, SSHCredential, SessionRecord, SessionType
from app.remote_ops.schemas import CommandResult
from app.security import decrypt_secret

logger = logging.getLogger(__name__)


class SSHConnectionPool:
    def __init__(self):
        self._pool: dict[str, asyncssh.SSHClientConnection] = {}
        self._lock = asyncio.Lock()

    async def get_connection(self, host: RemoteHost) -> asyncssh.SSHClientConnection:
        conn = self._pool.get(host.id)
        if conn is not None and not conn.is_closed():
            return conn

        db = SessionLocal()
        try:
            conn_kwargs = _build_connect_kwargs(host, db)
            conn = await asyncssh.connect(
                host.host,
                port=host.port,
                known_hosts=None,
                **conn_kwargs,
            )
            async with self._lock:
                existing = self._pool.get(host.id)
                if existing is not None and not existing.is_closed():
                    conn.close()
                    return existing
                self._pool[host.id] = conn
            return conn
        finally:
            db.close()

    async def invalidate(self, host_id: str) -> None:
        async with self._lock:
            conn = self._pool.pop(host_id, None)
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass

    async def close_all(self) -> None:
        async with self._lock:
            for conn in self._pool.values():
                try:
                    conn.close()
                except Exception:
                    pass
            self._pool.clear()


def _build_connect_kwargs(host: RemoteHost, db: Session) -> dict:
    kwargs: dict = {"username": host.username}

    if host.credential_id:
        cred = db.query(SSHCredential).filter(SSHCredential.id == host.credential_id).first()
        if cred:
            kwargs["username"] = cred.username
            if cred.auth_type.value == "key" and cred.private_key:
                decrypted = decrypt_secret(cred.private_key) or ""
                try:
                    key = asyncssh.import_private_key(decrypted)
                    kwargs["client_keys"] = [key]
                except Exception:
                    kwargs["client_keys"] = [decrypted]
            elif cred.auth_type.value == "password" and cred.password:
                kwargs["password"] = decrypt_secret(cred.password) or ""
            return kwargs

    if host.password:
        kwargs["password"] = host.password
    if host.ssh_key_path:
        kwargs["client_keys"] = [host.ssh_key_path]

    return kwargs


class SSHExecutor:
    def __init__(self, pool: SSHConnectionPool):
        self.pool = pool

    async def execute_command(
        self,
        host: RemoteHost,
        command: str,
        timeout: int = 30,
    ) -> CommandResult:
        try:
            conn = await self.pool.get_connection(host)
        except Exception as exc:
            return CommandResult(exit_code=1, stdout="", stderr=str(exc))

        try:
            result = await asyncio.wait_for(
                conn.run(command),
                timeout=timeout,
            )
            return CommandResult(
                exit_code=result.exit_status if result.exit_status is not None else (result.returncode or 0),
                stdout=result.stdout or "",
                stderr=result.stderr or "",
            )
        except asyncio.TimeoutError:
            return CommandResult(exit_code=124, stdout="", stderr=f"Timed out after {timeout}s")
        except Exception as exc:
            return CommandResult(exit_code=1, stdout="", stderr=str(exc))

    async def check_connection(self, host: RemoteHost, timeout: int = 10) -> tuple[bool, str]:
        try:
            conn = await self.pool.get_connection(host)
            return True, "Connection successful"
        except asyncio.TimeoutError:
            return False, f"Connection timed out after {timeout}s"
        except Exception as exc:
            return False, str(exc)

    async def execute_and_audit(
        self,
        host: RemoteHost,
        command: str,
        db: Session,
        timeout: int = 30,
    ) -> CommandResult:
        started = datetime.now(timezone.utc)
        result = await self.execute_command(host, command, timeout)
        finished = datetime.now(timezone.utc)

        session = SessionRecord(
            host_id=host.id,
            command=command,
            stdout=result.stdout,
            stderr=result.stderr,
            exit_code=result.exit_code,
            session_type=SessionType.command,
            started_at=started,
            finished_at=finished,
        )
        db.add(session)
        db.commit()

        return result


_pool: Optional[SSHConnectionPool] = None
_executor: Optional[SSHExecutor] = None


def get_pool() -> SSHConnectionPool:
    global _pool
    if _pool is None:
        _pool = SSHConnectionPool()
    return _pool


def get_executor() -> SSHExecutor:
    global _executor
    if _executor is None:
        _executor = SSHExecutor(get_pool())
    return _executor
