import asyncio
import base64
import logging
import re
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.remote_ops.models import RemoteHost
from app.remote_ops.schemas import (
    CommandResult,
    FileEntry,
    ScriptRunRequest,
    ScriptRunResponse,
)
from app.remote_ops.ssh_manager import get_executor, SSHExecutor

logger = logging.getLogger(__name__)

_PROJECT_ROOT = "./projects"


def _resolve_path(project_id: str, path: str = "") -> str:
    raw = path.strip().replace("\\", "/")
    while raw.startswith("/"):
        raw = raw[1:]

    segments = raw.split("/")
    if any(s in ("..", ".") for s in segments if s):
        raise ValueError(f"Traversal attempt blocked: {path}")

    if not segments or segments == [""]:
        return f"{_PROJECT_ROOT}/{project_id}"

    return f"{_PROJECT_ROOT}/{project_id}/{'/'.join(segments)}"


def _escape_arg(s: str) -> str:
    return "'" + s.replace("'", "'\\''") + "'"


class RMMFileManager:
    def __init__(self, executor: Optional[SSHExecutor] = None):
        self.executor = executor or get_executor()

    async def ensure_project_dir(self, host: RemoteHost, project_id: str) -> str:
        remote_path = _resolve_path(project_id)
        cmd = f"mkdir -p {_escape_arg(remote_path)} && echo OK"
        result = await self.executor.execute_command(host, cmd, timeout=30)
        if result.exit_code == 0:
            return remote_path
        raise RuntimeError(f"Failed to create project dir: {result.stderr}")

    async def list_files(self, host: RemoteHost, project_id: str, path: str = "") -> list[FileEntry]:
        remote_path = _resolve_path(project_id, path)
        cmd = f"ls -la --time-style=long-iso {_escape_arg(remote_path)} 2>/dev/null | tail -n +2"
        result = await self.executor.execute_command(host, cmd, timeout=30)
        if result.exit_code != 0:
            logger.warning("list_files failed: %s", result.stderr)
            return []

        entries: list[FileEntry] = []
        for line in result.stdout.strip().split("\n"):
            line = line.strip()
            if not line:
                continue
            parts = line.split()
            if len(parts) < 8:
                continue
            rights = parts[0]
            size_str = parts[4]
            name = " ".join(parts[7:])
            is_dir = rights.startswith("d")
            try:
                size = int(size_str) if not is_dir else 0
            except ValueError:
                size = 0
            entry_path = f"{remote_path}/{name}"
            entries.append(FileEntry(
                name=name,
                path=entry_path.lstrip("./"),
                is_dir=is_dir,
                size=size,
            ))
        return entries

    async def read_file(self, host: RemoteHost, project_id: str, path: str) -> str:
        remote_path = _resolve_path(project_id, path)
        check_dir = f"[ -d {_escape_arg(remote_path)} ] && echo 'IS_DIR' || echo 'NOT_DIR'"
        check_result = await self.executor.execute_command(host, check_dir, timeout=10)
        if check_result.stdout.strip() == "IS_DIR":
            raise ValueError(f"Path is a directory, not a file: {path}")
        cmd = f"cat {_escape_arg(remote_path)} 2>/dev/null"
        result = await self.executor.execute_command(host, cmd, timeout=30)
        if result.exit_code != 0:
            raise FileNotFoundError(f"Failed to read file: {result.stderr or 'file not found'}")
        return result.stdout

    async def write_file(self, host: RemoteHost, project_id: str, path: str, content: str) -> str:
        remote_path = _resolve_path(project_id, path)
        dir_part = "/".join(remote_path.split("/")[:-1])
        encoded = base64.b64encode(content.encode("utf-8")).decode("ascii")
        cmd = f"mkdir -p {_escape_arg(dir_part)} && echo {_escape_arg(encoded)} | base64 -d > {_escape_arg(remote_path)} && echo OK"
        result = await self.executor.execute_command(host, cmd, timeout=30)
        if result.exit_code != 0:
            raise RuntimeError(f"Failed to write file: {result.stderr}")
        return remote_path.lstrip("./")

    async def delete_file(self, host: RemoteHost, project_id: str, path: str) -> bool:
        remote_path = _resolve_path(project_id, path)
        cmd = f"rm -rf {_escape_arg(remote_path)} 2>/dev/null && echo DELETED || echo NOT_FOUND"
        result = await self.executor.execute_command(host, cmd, timeout=30)
        return "DELETED" in result.stdout


class RMMScriptRunner:
    def __init__(self, executor: Optional[SSHExecutor] = None):
        self.executor = executor or get_executor()

    async def run_script(
        self,
        host: RemoteHost,
        script_content: str,
        timeout: int = 60,
    ) -> ScriptRunResponse:
        encoded = base64.b64encode(script_content.encode("utf-8")).decode("ascii")
        script_path = f"/tmp/rmm_script_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}.sh"
        cmd = (
            f"echo {_escape_arg(encoded)} | base64 -d > {_escape_arg(script_path)} && "
            f"chmod +x {_escape_arg(script_path)} && "
            f"{_escape_arg(script_path)} 2>&1; "
            f"EXITCODE=$?; "
            f"rm -f {_escape_arg(script_path)}; "
            f"exit $EXITCODE"
        )
        result = await self.executor.execute_command(host, cmd, timeout=timeout)
        return ScriptRunResponse(
            exit_code=result.exit_code,
            stdout=result.stdout,
            stderr=result.stderr,
            timed_out=result.exit_code == 124,
        )

    async def schedule_script(
        self,
        host: RemoteHost,
        script_content: str,
        cron_expression: str,
        db: Optional[Session] = None,
    ) -> str:
        encoded = base64.b64encode(script_content.encode("utf-8")).decode("ascii")
        script_path = f"/tmp/rmm_scheduled_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}.sh"
        write_cmd = (
            f"echo {_escape_arg(encoded)} | base64 -d > {_escape_arg(script_path)} && "
            f"chmod +x {_escape_arg(script_path)} && "
            f"echo SCHEDULED"
        )
        write_result = await self.executor.execute_command(host, write_cmd, timeout=30)
        if write_result.exit_code != 0:
            raise RuntimeError(f"Failed to stage script: {write_result.stderr}")

        cron_cmd = (
            f"(crontab -l 2>/dev/null; echo '{cron_expression} {script_path}') | crontab - && "
            f"echo INSTALLED"
        )
        cron_result = await self.executor.execute_command(host, cron_cmd, timeout=30)
        if cron_result.exit_code != 0:
            raise RuntimeError(f"Failed to install cron: {cron_result.stderr}")

        close_db = False
        if db is None:
            db = SessionLocal()
            close_db = True
        try:
            from app.scheduler.models import ScheduledJob
            job = ScheduledJob(
                name=f"RMM Script on {host.name}",
                description=f"Scheduled script via RMM",
                cron_expression=cron_expression,
            )
            db.add(job)
            db.commit()
            return f"Scheduled script on {host.name} (cron: {cron_expression}). Script at: {script_path}"
        finally:
            if close_db:
                db.close()
