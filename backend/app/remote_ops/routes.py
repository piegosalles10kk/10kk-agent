import asyncio
import json
from datetime import datetime, timezone
from typing import Optional

import asyncssh
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.database import get_db
from app.remote_ops.models import (
    AllowlistedCommand,
    CommandRun,
    CommandStatus,
    RemoteHost,
    SessionRecord,
    SSHCredential,
)
from app.remote_ops.schemas import (
    AllowlistedCommandResponse,
    CommandResult,
    CommandRunCreate,
    CommandRunResponse,
    ConnectionTestResult,
    FileEnsureResponse,
    FileEntry,
    FileWriteRequest,
    RemoteHostCreate,
    RemoteHostResponse,
    ScriptRunRequest,
    ScriptRunResponse,
    SessionRecordResponse,
    SSHCredentialCreate,
    SSHCredentialResponse,
    SSHHostSummary,
)
from app.remote_ops.rmm import RMMFileManager, RMMScriptRunner, _resolve_path
from app.remote_ops.ssh_manager import get_executor
from app.security import decrypt_secret, encrypt_secret

router = APIRouter(prefix="/api/remote-ops", tags=["remote_ops"])


@router.get("/hosts", response_model=list[RemoteHostResponse])
async def list_hosts(project_id: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(RemoteHost)
    if project_id:
        q = q.filter(RemoteHost.project_id == project_id)
    return q.all()


@router.post("/hosts", response_model=RemoteHostResponse, status_code=201)
async def create_host(data: RemoteHostCreate, db: Session = Depends(get_db)):
    host = RemoteHost(**data.model_dump())
    db.add(host)
    db.commit()
    db.refresh(host)
    return host


@router.get("/hosts/{host_id}", response_model=RemoteHostResponse)
async def get_host(host_id: str, db: Session = Depends(get_db)):
    host = db.query(RemoteHost).filter(RemoteHost.id == host_id).first()
    if not host:
        raise HTTPException(status_code=404, detail="Remote host not found")
    return host


@router.post("/hosts/{host_id}/test", response_model=ConnectionTestResult)
async def test_connection(host_id: str, db: Session = Depends(get_db)):
    host = db.query(RemoteHost).filter(RemoteHost.id == host_id).first()
    if not host:
        raise HTTPException(status_code=404, detail="Remote host not found")

    executor = get_executor()
    result = await executor.execute_command(host, "echo OK", timeout=15)
    ok = result.exit_code == 0 and "OK" in result.stdout
    return ConnectionTestResult(
        ok=ok,
        detail=result.stderr if not ok else "Connection successful",
        stdout=result.stdout.strip(),
    )


@router.post("/hosts/{host_id}/status", response_model=SSHHostSummary)
async def host_status(host_id: str, db: Session = Depends(get_db)):
    host = db.query(RemoteHost).filter(RemoteHost.id == host_id).first()
    if not host:
        raise HTTPException(status_code=404, detail="Remote host not found")

    executor = get_executor()
    connection_ok, connection_detail = await executor.check_connection(host)

    return SSHHostSummary(
        host_id=host.id,
        name=host.name,
        host=host.host,
        port=host.port,
        is_active=host.is_active,
        connection_ok=connection_ok,
        connection_detail=connection_detail,
    )


@router.get("/runs", response_model=list[CommandRunResponse])
async def list_runs(host_id: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(CommandRun)
    if host_id:
        q = q.filter(CommandRun.host_id == host_id)
    return q.order_by(CommandRun.started_at.desc()).all()


@router.post("/run", response_model=CommandRunResponse)
async def run_command(data: CommandRunCreate, db: Session = Depends(get_db)):
    host = db.query(RemoteHost).filter(RemoteHost.id == data.host_id).first()
    if not host:
        raise HTTPException(status_code=404, detail="Remote host not found")

    allowlist = db.query(AllowlistedCommand).all()
    if allowlist and not any(cmd.pattern in data.command for cmd in allowlist):
        raise HTTPException(status_code=403, detail="Command not in allowlist")

    run = CommandRun(
        host_id=data.host_id,
        agent_run_id=data.agent_run_id,
        command=data.command,
        status=CommandStatus.running,
    )
    db.add(run)
    db.flush()

    executor = get_executor()
    result = await executor.execute_command(host, data.command)
    run.exit_code = result.exit_code
    run.stdout = result.stdout
    run.stderr = result.stderr
    run.status = CommandStatus.completed if result.exit_code == 0 else CommandStatus.failed
    run.finished_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(run)
    return run


@router.get("/allowlist", response_model=list[AllowlistedCommandResponse])
async def list_allowlist(db: Session = Depends(get_db)):
    return db.query(AllowlistedCommand).all()


@router.get("/audit", response_model=list[SessionRecordResponse])
async def list_audit(
    host_id: Optional[str] = None,
    db: Session = Depends(get_db),
):
    q = db.query(SessionRecord)
    if host_id:
        q = q.filter(SessionRecord.host_id == host_id)
    return q.order_by(SessionRecord.started_at.desc()).all()


@router.post("/credentials", response_model=SSHCredentialResponse, status_code=201)
async def create_credential(data: SSHCredentialCreate, db: Session = Depends(get_db)):
    cred = SSHCredential(
        name=data.name,
        auth_type=data.auth_type,
        username=data.username,
    )
    if data.private_key:
        cred.private_key = encrypt_secret(data.private_key)
    if data.password:
        cred.password = encrypt_secret(data.password)
    db.add(cred)
    db.commit()
    db.refresh(cred)
    return cred


@router.get("/credentials", response_model=list[SSHCredentialResponse])
async def list_credentials(db: Session = Depends(get_db)):
    return db.query(SSHCredential).all()


@router.get("/credentials/{cred_id}", response_model=SSHCredentialResponse)
async def get_credential(cred_id: str, db: Session = Depends(get_db)):
    cred = db.query(SSHCredential).filter(SSHCredential.id == cred_id).first()
    if not cred:
        raise HTTPException(status_code=404, detail="SSH credential not found")
    return cred


@router.delete("/credentials/{cred_id}", status_code=204)
async def delete_credential(cred_id: str, db: Session = Depends(get_db)):
    cred = db.query(SSHCredential).filter(SSHCredential.id == cred_id).first()
    if not cred:
        raise HTTPException(status_code=404, detail="SSH credential not found")
    db.delete(cred)
    db.commit()
    return None


# ── RMM Endpoints ────────────────────────────────────────────────────────────────

@router.post("/hosts/{host_id}/projects/{project_id}/ensure", response_model=FileEnsureResponse)
async def ensure_project_dir(host_id: str, project_id: str, db: Session = Depends(get_db)):
    host = db.query(RemoteHost).filter(RemoteHost.id == host_id).first()
    if not host:
        raise HTTPException(status_code=404, detail="Remote host not found")
    fm = RMMFileManager(executor=get_executor())
    try:
        path = await fm.ensure_project_dir(host, project_id)
        return FileEnsureResponse(project_id=project_id, path=path)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/hosts/{host_id}/projects/{project_id}/files", response_model=list[FileEntry])
async def list_remote_files(
    host_id: str,
    project_id: str,
    path: str = "",
    db: Session = Depends(get_db),
):
    host = db.query(RemoteHost).filter(RemoteHost.id == host_id).first()
    if not host:
        raise HTTPException(status_code=404, detail="Remote host not found")
    fm = RMMFileManager(executor=get_executor())
    try:
        return await fm.list_files(host, project_id, path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/hosts/{host_id}/projects/{project_id}/files/read", response_model=dict)
async def read_remote_file(
    host_id: str,
    project_id: str,
    path: str,
    db: Session = Depends(get_db),
):
    host = db.query(RemoteHost).filter(RemoteHost.id == host_id).first()
    if not host:
        raise HTTPException(status_code=404, detail="Remote host not found")
    fm = RMMFileManager(executor=get_executor())
    try:
        content = await fm.read_file(host, project_id, path)
        return {"path": path, "content": content}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/hosts/{host_id}/projects/{project_id}/files/write", response_model=dict)
async def write_remote_file(
    host_id: str,
    project_id: str,
    data: FileWriteRequest,
    db: Session = Depends(get_db),
):
    host = db.query(RemoteHost).filter(RemoteHost.id == host_id).first()
    if not host:
        raise HTTPException(status_code=404, detail="Remote host not found")
    fm = RMMFileManager(executor=get_executor())
    try:
        saved_path = await fm.write_file(host, project_id, data.path, data.content)
        return {"path": saved_path, "status": "written"}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.delete("/hosts/{host_id}/projects/{project_id}/files", response_model=dict)
async def delete_remote_file(
    host_id: str,
    project_id: str,
    path: str,
    db: Session = Depends(get_db),
):
    host = db.query(RemoteHost).filter(RemoteHost.id == host_id).first()
    if not host:
        raise HTTPException(status_code=404, detail="Remote host not found")
    fm = RMMFileManager(executor=get_executor())
    try:
        deleted = await fm.delete_file(host, project_id, path)
        return {"path": path, "deleted": deleted}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/hosts/{host_id}/run-script", response_model=ScriptRunResponse)
async def run_remote_script(
    host_id: str,
    data: ScriptRunRequest,
    db: Session = Depends(get_db),
):
    host = db.query(RemoteHost).filter(RemoteHost.id == host_id).first()
    if not host:
        raise HTTPException(status_code=404, detail="Remote host not found")
    runner = RMMScriptRunner(executor=get_executor())
    try:
        return await runner.run_script(host, data.script_content, timeout=data.timeout)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.websocket("/ws/{host_id}")
async def websocket_terminal(websocket: WebSocket, host_id: str, db: Session = Depends(get_db)):
    host = db.query(RemoteHost).filter(RemoteHost.id == host_id).first()
    if not host:
        await websocket.close(code=4404, reason="Remote host not found")
        return

    executor = get_executor()
    try:
        conn = await executor.pool.get_connection(host)
    except Exception as exc:
        await websocket.accept()
        await websocket.send_text(json.dumps({"error": str(exc)}))
        await websocket.close()
        return

    await websocket.accept()
    done = asyncio.Event()
    write_task: Optional[asyncio.Task] = None

    async def read_stdout(process: asyncssh.SSHClientProcess) -> None:
        try:
            while not process.stdout.at_eof():
                data = await process.stdout.read(4096)
                if data:
                    await websocket.send_bytes(data)
                else:
                    break
        except Exception:
            pass
        finally:
            done.set()

    async def read_stderr(process: asyncssh.SSHClientProcess) -> None:
        try:
            while not process.stderr.at_eof():
                data = await process.stderr.read(4096)
                if data:
                    await websocket.send_bytes(data)
                else:
                    break
        except Exception:
            pass

    async def write_stdin(process: asyncssh.SSHClientProcess) -> None:
        try:
            while not done.is_set():
                try:
                    raw = await asyncio.wait_for(websocket.receive(), timeout=1.0)
                except asyncio.TimeoutError:
                    continue
                if raw["type"] == "websocket.disconnect":
                    break
                if "text" in raw:
                    try:
                        msg = json.loads(raw["text"])
                        if "resize" in msg:
                            rows = msg["resize"].get("rows", 24)
                            cols = msg["resize"].get("cols", 80)
                            process.change_terminal_size(cols, rows, 0, 0)
                    except json.JSONDecodeError:
                        process.stdin.write(raw["text"].encode())
                elif "bytes" in raw:
                    process.stdin.write(raw["bytes"])
        except WebSocketDisconnect:
            pass
        except Exception:
            pass
        finally:
            done.set()

    try:
        process = await conn.create_process(term_type="xterm")
        write_task = asyncio.ensure_future(write_stdin(process))
        await asyncio.gather(read_stdout(process), read_stderr(process), return_exceptions=True)
        done.set()
        if write_task and not write_task.done():
            write_task.cancel()
    except Exception:
        pass
    finally:
        if write_task and not write_task.done():
            write_task.cancel()
            try:
                await write_task
            except (asyncio.CancelledError, Exception):
                pass
        try:
            process.close()
        except Exception:
            pass
