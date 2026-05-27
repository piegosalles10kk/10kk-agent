"""
MCP Tool Executor — runs MCP server commands as subprocesses with stdin JSON input.
"""

import asyncio
import json
import logging
import time
from typing import Optional

from sqlalchemy.orm import Session

from app.mcp.models import MCPPermissionLevel, MCPServer, MCPTool, MCPToolPermission

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT_SECONDS = 30


class MCPExecutionResult:
    def __init__(
        self,
        stdout: str,
        stderr: str,
        exit_code: int,
        execution_time_ms: float,
        timed_out: bool = False,
    ):
        self.stdout = stdout
        self.stderr = stderr
        self.exit_code = exit_code
        self.execution_time_ms = execution_time_ms
        self.timed_out = timed_out

    def to_dict(self) -> dict:
        return {
            "stdout": self.stdout,
            "stderr": self.stderr,
            "exit_code": self.exit_code,
            "execution_time_ms": self.execution_time_ms,
            "timed_out": self.timed_out,
        }


class MCPPermissionError(Exception):
    pass


class MCPExecutor:
    def __init__(self, db: Session):
        self.db = db

    def execute_sync(
        self,
        server_id: str,
        tool_name: str,
        input_params: dict,
        agent_id: Optional[str] = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> dict:
        """Synchronous wrapper for the async execute method."""
        import asyncio as _asyncio
        loop = _asyncio.new_event_loop()
        try:
            result = loop.run_until_complete(
                self.execute(server_id, tool_name, input_params, agent_id, timeout)
            )
            return result.to_dict()
        finally:
            loop.close()

    def check_permissions(self, tool: MCPTool, agent_id: Optional[str] = None) -> bool:
        active_perms = (
            self.db.query(MCPToolPermission)
            .filter(
                MCPToolPermission.tool_id == tool.id,
                MCPToolPermission.is_active == True,
            )
            .all()
        )

        if not active_perms:
            any_perms = (
                self.db.query(MCPToolPermission)
                .filter(MCPToolPermission.tool_id == tool.id)
                .first()
            )
            if any_perms:
                return False
            return True

        if agent_id:
            agent_perm = next(
                (p for p in active_perms if p.agent_id == agent_id),
                None,
            )
            if agent_perm and agent_perm.permission_level in (
                MCPPermissionLevel.execute,
                MCPPermissionLevel.admin,
            ):
                return True
            return False

        wildcard_perm = next(
            (p for p in active_perms if p.agent_id is None),
            None,
        )
        if wildcard_perm and wildcard_perm.permission_level in (
            MCPPermissionLevel.execute,
            MCPPermissionLevel.admin,
        ):
            return True
        return False

    async def execute(
        self,
        server_id: str,
        tool_name: str,
        input_params: dict,
        agent_id: Optional[str] = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> MCPExecutionResult:
        server = self.db.query(MCPServer).filter(MCPServer.id == server_id).first()
        if not server:
            raise ValueError(f"MCPServer not found: {server_id}")

        if not server.is_active:
            raise ValueError(f"MCPServer is not active: {server.name}")

        tool = (
            self.db.query(MCPTool)
            .filter(
                MCPTool.server_id == server_id,
                MCPTool.name == tool_name,
                MCPTool.is_active == True,
            )
            .first()
        )
        if not tool:
            raise ValueError(f"MCPTool not found: {tool_name} on server {server.name}")

        if not self.check_permissions(tool, agent_id):
            raise MCPPermissionError(
                f"Permission denied for tool '{tool.name}' (agent={agent_id})"
            )

        command = server.command
        args = list(server.args) if server.args else []
        env = dict(server.env) if server.env else {}

        combined_env = dict()
        combined_env.update(env)

        input_json = json.dumps(input_params) if input_params else "{}"

        logger.info(
            "MCP execute: server=%s tool=%s command=%s args=%s",
            server.name,
            tool.name,
            command,
            args,
        )

        start_time = time.time()
        timed_out = False

        try:
            process = await asyncio.create_subprocess_exec(
                command,
                *args,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=combined_env,
            )

            try:
                stdout_bytes, stderr_bytes = await asyncio.wait_for(
                    process.communicate(input=input_json.encode("utf-8")),
                    timeout=timeout,
                )
            except asyncio.TimeoutError:
                timed_out = True
                try:
                    process.kill()
                except Exception:
                    pass
                try:
                    stdout_bytes, stderr_bytes = await asyncio.wait_for(
                        process.communicate(),
                        timeout=5,
                    )
                except Exception:
                    stdout_bytes = b""
                    stderr_bytes = b"[MCP TIMEOUT] Process killed after timeout.".encode("utf-8")

            elapsed_ms = (time.time() - start_time) * 1000

            stdout_text = stdout_bytes.decode("utf-8", errors="replace")
            stderr_text = stderr_bytes.decode("utf-8", errors="replace")
            exit_code = process.returncode if process.returncode is not None else -1

            logger.info(
                "MCP execute finished: server=%s tool=%s exit=%d elapsed=%.0fms",
                server.name,
                tool.name,
                exit_code,
                elapsed_ms,
            )

            return MCPExecutionResult(
                stdout=stdout_text,
                stderr=stderr_text,
                exit_code=exit_code,
                execution_time_ms=elapsed_ms,
                timed_out=timed_out,
            )

        except FileNotFoundError as exc:
            elapsed_ms = (time.time() - start_time) * 1000
            logger.error("MCP execute: command not found: %s", command)
            return MCPExecutionResult(
                stdout="",
                stderr=f"Command not found: {command} — {exc}",
                exit_code=-1,
                execution_time_ms=elapsed_ms,
                timed_out=False,
            )
        except Exception as exc:
            elapsed_ms = (time.time() - start_time) * 1000
            logger.error("MCP execute error: %s", exc)
            return MCPExecutionResult(
                stdout="",
                stderr=f"Execution error: {exc}",
                exit_code=-1,
                execution_time_ms=elapsed_ms,
                timed_out=False,
            )


def execute_mcp_tool_sync(
    db: Session,
    server_id: str,
    tool_name: str,
    input_params: dict,
    agent_id: Optional[str] = None,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> dict:
    """Synchronous wrapper that runs the async executor via asyncio.run()."""
    executor = MCPExecutor(db)

    async def _run():
        return await executor.execute(server_id, tool_name, input_params, agent_id, timeout)

    result = asyncio.run(_run())
    return result.to_dict()
