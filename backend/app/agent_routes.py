"""
Agent Node enrollment — replica do fluxo Nexus Deployment Platform.

Fluxo:
1. POST /api/v1/agent/nodes  → cria Node, retorna node + enrollToken (JWT 1h)
2. POST /api/v1/agent/enroll  → valida enrollToken, retorna agentToken (JWT permanente)
3. WS  /ws/agent              → agente conecta com Bearer agentToken
"""

import hashlib
import os
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt as pyjwt
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse, Response
from sqlalchemy import Column, DateTime, String, func
from sqlalchemy.orm import Session

from app.database import Base, get_db
from app.core.config import get_settings

agent_router = APIRouter(prefix="/api/v1/agent", tags=["agent_nodes"])


class AgentNode(Base):
    __tablename__ = "agent_nodes"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String, nullable=False)
    token = Column(String, unique=True, nullable=False)  # 64-char hex
    os = Column(String, default="unknown")
    arch = Column(String, default="unknown")
    status = Column(String, default="OFFLINE")
    version = Column(String, default="v1.0.0")
    ip_address = Column(String, nullable=True)
    last_ping = Column(DateTime, server_default=func.now())
    created_at = Column(DateTime, server_default=func.now())


def _jwt_secret() -> str:
    return get_settings().database_url + "-agent-secret"


def _sign_enroll_jwt(node_id: str) -> str:
    return pyjwt.encode(
        {"nodeId": node_id, "purpose": "enroll", "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
        _jwt_secret(),
        algorithm="HS256",
    )


def _sign_agent_jwt(node_id: str) -> str:
    return pyjwt.encode(
        {"nodeId": node_id},
        _jwt_secret(),
        algorithm="HS256",
    )


def verify_agent_token(token: str) -> dict | None:
    try:
        return pyjwt.decode(token, _jwt_secret(), algorithms=["HS256"])
    except Exception:
        return None


def _node_to_dict(node: AgentNode) -> dict:
    return {
        "id": node.id,
        "name": node.name,
        "os": node.os,
        "arch": node.arch,
        "status": node.status,
        "version": node.version,
        "ipAddress": node.ip_address,
        "lastPing": node.last_ping.isoformat() if node.last_ping else None,
        "createdAt": node.created_at.isoformat() if node.created_at else None,
    }


@agent_router.post("/nodes")
def create_node(payload: dict, request: Request, db: Session = __import__("fastapi").Depends(get_db)):
    name = str(payload.get("name", "")).strip()
    if not name:
        raise HTTPException(status_code=400, detail="Nome obrigatorio")

    token = hashlib.sha256(os.urandom(64)).hexdigest()
    node = AgentNode(name=name, token=token, status="OFFLINE")
    db.add(node)
    db.flush()
    db.commit()
    db.refresh(node)

    enroll_token = _sign_enroll_jwt(node.id)
    return {
        "status": "success",
        "data": {
            "node": {
                "token": node.token,
                **_node_to_dict(node),
            },
            "enrollToken": enroll_token,
        },
    }


@agent_router.post("/enroll")
def enroll_agent(request: Request, db: Session = __import__("fastapi").Depends(get_db)):
    auth = request.headers.get("authorization", "")
    token = auth.replace("Bearer ", "") if auth else ""
    if not token:
        raise HTTPException(status_code=401, detail="Token ausente")

    try:
        decoded = pyjwt.decode(token, _jwt_secret(), algorithms=["HS256"])
    except Exception:
        raise HTTPException(status_code=401, detail="Token invalido ou expirado")

    if decoded.get("purpose") != "enroll":
        raise HTTPException(status_code=401, detail="Token nao e de enrollment")

    node_id = decoded.get("nodeId")
    node = db.get(AgentNode, node_id)
    if not node:
        raise HTTPException(status_code=404, detail="Node nao encontrado")

    agent_token = _sign_agent_jwt(node.id)
    db.commit()
    return {"status": "success", "data": {"nodeToken": agent_token}}


@agent_router.get("/nodes")
def list_nodes(db: Session = __import__("fastapi").Depends(get_db)):
    nodes = db.query(AgentNode).order_by(AgentNode.created_at.desc()).all()
    return [_node_to_dict(n) for n in nodes]


@agent_router.get("/nodes/{node_id}")
def get_node(node_id: str, db: Session = __import__("fastapi").Depends(get_db)):
    node = db.get(AgentNode, node_id)
    if not node:
        raise HTTPException(status_code=404, detail="Node nao encontrado")
    return _node_to_dict(node)


@agent_router.post("/nodes/{node_id}/command")
def send_node_command(node_id: str, payload: dict, db: Session = __import__("fastapi").Depends(get_db)):
    node = db.get(AgentNode, node_id)
    if not node:
        raise HTTPException(status_code=404, detail="Node nao encontrado")
    if node.status != "ONLINE":
        raise HTTPException(status_code=409, detail="Node offline")

    from app.platform.routes import pop_agent_command_result, send_agent_command_to_socket

    request_id = str(uuid.uuid4())
    action = str(payload.get("action") or "shell")
    command = {
        "action": action,
        "type": action,
        "requestId": request_id,
        **{key: value for key, value in payload.items() if key not in {"action", "type", "requestId"}},
    }
    if action in {"list_files", "read_file", "write_file", "delete_file"}:
        command.setdefault("projectId", "host")
        command.setdefault("imageName", "host")
        if "path" in command and "filePath" not in command:
            command["filePath"] = command["path"]
        if "content" in command and "fileContent" not in command:
            command["fileContent"] = command["content"]
    if not send_agent_command_to_socket(node_id, command):
        raise HTTPException(status_code=409, detail="Node nao esta conectado")

    deadline = time.time() + float(payload.get("timeoutSeconds") or 12)
    shell_chunks: list[dict] = []
    while time.time() < deadline:
        result = pop_agent_command_result(request_id)
        if result:
            if action == "shell":
                if result.get("type") == "shell_output":
                    shell_chunks.append(result)
                    continue
                if result.get("type") == "shell_exit":
                    stdout = "".join(str(chunk.get("stdout") or "") for chunk in shell_chunks)
                    stderr = "".join(str(chunk.get("stderr") or "") for chunk in shell_chunks)
                    message = "".join(str(chunk.get("message") or "") for chunk in shell_chunks)
                    return {
                        **result,
                        "stdout": stdout,
                        "stderr": stderr,
                        "message": stdout or stderr or message or result.get("message") or "",
                    }
            return result
        time.sleep(0.2)
    if action == "shell" and shell_chunks:
        stdout = "".join(str(chunk.get("stdout") or "") for chunk in shell_chunks)
        stderr = "".join(str(chunk.get("stderr") or "") for chunk in shell_chunks)
        message = "".join(str(chunk.get("message") or "") for chunk in shell_chunks)
        return {"type": "shell_output", "requestId": request_id, "stdout": stdout, "stderr": stderr, "message": stdout or stderr or message}
    return {"type": "accepted", "requestId": request_id, "message": "Comando enviado; resposta ainda pendente."}


@agent_router.delete("/nodes/{node_id}")
def delete_node(node_id: str, db: Session = __import__("fastapi").Depends(get_db)):
    node = db.get(AgentNode, node_id)
    if not node:
        raise HTTPException(status_code=404, detail="Node nao encontrado")
    db.delete(node)
    db.commit()
    return {"status": "success"}


# ── Download endpoints (publicos) ────────────────────────────────────────────

_AGENT_DIR = Path(__file__).parent.parent / "agent"

download_router = APIRouter(tags=["downloads"])


@download_router.get("/downloads/install.sh", response_class=PlainTextResponse)
def download_install_sh():
    path = _AGENT_DIR / "install.sh"
    if path.exists():
        return path.read_text()
    return "#!/bin/bash\necho 'install.sh not found'", 404


@download_router.get("/downloads/install.ps1", response_class=PlainTextResponse)
def download_install_ps1():
    path = _AGENT_DIR / "install.ps1"
    if path.exists():
        return path.read_text()
    return "# install.ps1 not found", 404


@download_router.get("/downloads/agent.py", response_class=PlainTextResponse)
def download_agent_py():
    path = _AGENT_DIR / "agent.py"
    if path.exists():
        return path.read_text()
    return "# agent.py not found", 404


@download_router.get("/downloads/nexus-agent-linux")
def download_nexus_agent_linux():
    path = _AGENT_DIR / "nexus-agent-linux"
    if path.exists():
        return FileResponse(str(path), media_type="application/octet-stream", filename="nexus-agent")
    return Response("binary not found", status_code=404)


@download_router.get("/downloads/nexus-agent-windows.exe")
def download_nexus_agent_windows():
    path = _AGENT_DIR / "nexus-agent-windows.exe"
    if path.exists():
        return FileResponse(str(path), media_type="application/octet-stream", filename="nexus-agent.exe")
    return Response("binary not found", status_code=404)
