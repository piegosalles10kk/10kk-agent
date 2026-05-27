from typing import Optional
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.mcp.models import (
    FileOperationLog, MCPServer, MCPTool, MCPToolPermission,
    PatchRequest, PatchReview, PatchStatus,
)
from app.mcp.schemas import (
    MCPServerCreate, MCPServerResponse,
    MCPToolCreate, MCPToolResponse,
    MCPToolPermissionCreate, MCPToolPermissionResponse,
    PatchRequestCreate, PatchRequestResponse, PatchReviewCreate,
)


class MCPExecuteRequest(BaseModel):
    tool_name: str
    input_params: dict = {}
    agent_id: Optional[str] = None
    timeout: float = 30.0


class MCPExecuteResponse(BaseModel):
    stdout: str
    stderr: str
    exit_code: int
    execution_time_ms: float
    timed_out: bool

router = APIRouter(prefix="/api/mcp", tags=["mcp"])


# --- Servers ---

@router.get("/servers", response_model=list[MCPServerResponse])
def list_servers(db: Session = Depends(get_db)):
    return db.query(MCPServer).order_by(MCPServer.created_at.desc()).all()


@router.post("/servers", response_model=MCPServerResponse, status_code=201)
def create_server(data: MCPServerCreate, db: Session = Depends(get_db)):
    server = MCPServer(**data.model_dump())
    db.add(server)
    db.commit()
    db.refresh(server)
    return server


@router.post("/servers/{server_id}/toggle", response_model=MCPServerResponse)
def toggle_server(server_id: str, db: Session = Depends(get_db)):
    server = db.query(MCPServer).filter(MCPServer.id == server_id).first()
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")
    server.is_active = not server.is_active
    db.commit()
    db.refresh(server)
    return server


# --- Tools ---

@router.get("/servers/{server_id}/tools", response_model=list[MCPToolResponse])
def list_tools(server_id: str, db: Session = Depends(get_db)):
    server = db.query(MCPServer).filter(MCPServer.id == server_id).first()
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")
    return db.query(MCPTool).filter(MCPTool.server_id == server_id).all()


@router.post("/servers/{server_id}/tools", response_model=MCPToolResponse, status_code=201)
def create_tool(server_id: str, data: MCPToolCreate, db: Session = Depends(get_db)):
    server = db.query(MCPServer).filter(MCPServer.id == server_id).first()
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")
    tool = MCPTool(server_id=server_id, **data.model_dump(exclude={"server_id"}))
    db.add(tool)
    db.commit()
    db.refresh(tool)
    return tool


@router.get("/tools/{tool_id}", response_model=MCPToolResponse)
def get_tool(tool_id: str, db: Session = Depends(get_db)):
    tool = db.query(MCPTool).filter(MCPTool.id == tool_id).first()
    if not tool:
        raise HTTPException(status_code=404, detail="Tool not found")
    return tool


# --- Permissions ---

@router.get("/tools/{tool_id}/permissions", response_model=list[MCPToolPermissionResponse])
def list_permissions(tool_id: str, db: Session = Depends(get_db)):
    tool = db.query(MCPTool).filter(MCPTool.id == tool_id).first()
    if not tool:
        raise HTTPException(status_code=404, detail="Tool not found")
    return db.query(MCPToolPermission).filter(MCPToolPermission.tool_id == tool_id).all()


@router.post("/tools/{tool_id}/permissions", response_model=MCPToolPermissionResponse, status_code=201)
def grant_permission(tool_id: str, data: MCPToolPermissionCreate, db: Session = Depends(get_db)):
    tool = db.query(MCPTool).filter(MCPTool.id == tool_id).first()
    if not tool:
        raise HTTPException(status_code=404, detail="Tool not found")
    perm = MCPToolPermission(tool_id=tool_id, **data.model_dump())
    db.add(perm)
    db.commit()
    db.refresh(perm)
    return perm


@router.patch("/permissions/{permission_id}/revoke", response_model=MCPToolPermissionResponse)
def revoke_permission(permission_id: str, db: Session = Depends(get_db)):
    perm = db.query(MCPToolPermission).filter(MCPToolPermission.id == permission_id).first()
    if not perm:
        raise HTTPException(status_code=404, detail="Permission not found")
    perm.is_active = False
    db.commit()
    db.refresh(perm)
    return perm


# --- Patches ---

@router.get("/patches", response_model=list[PatchRequestResponse])
def list_patches(status: Optional[PatchStatus] = None, db: Session = Depends(get_db)):
    q = db.query(PatchRequest)
    if status:
        q = q.filter(PatchRequest.status == status)
    return q.order_by(PatchRequest.created_at.desc()).all()


@router.post("/patches", response_model=PatchRequestResponse, status_code=201)
def create_patch(data: PatchRequestCreate, db: Session = Depends(get_db)):
    patch = PatchRequest(**data.model_dump())
    db.add(patch)
    db.commit()
    db.refresh(patch)
    return patch


@router.post("/patches/{patch_id}/review", response_model=PatchRequestResponse)
def review_patch(patch_id: str, data: PatchReviewCreate, db: Session = Depends(get_db)):
    patch = db.query(PatchRequest).filter(PatchRequest.id == patch_id).first()
    if not patch:
        raise HTTPException(status_code=404, detail="Patch request not found")
    review = PatchReview(
        patch_request_id=patch_id,
        decision=data.decision,
        comment=data.comment,
    )
    db.add(review)
    patch.status = PatchStatus.approved if data.decision == "approved" else PatchStatus.rejected
    patch.decided_at = datetime.utcnow()
    db.commit()
    db.refresh(patch)
    return patch


# --- Execution ---

@router.post("/servers/{server_id}/tools/{tool_id}/execute", response_model=MCPExecuteResponse)
def execute_tool(server_id: str, tool_id: str, data: MCPExecuteRequest, db: Session = Depends(get_db)):
    server = db.query(MCPServer).filter(MCPServer.id == server_id).first()
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")
    if not server.is_active:
        raise HTTPException(status_code=400, detail="Server is not active")

    tool = db.query(MCPTool).filter(MCPTool.id == tool_id, MCPTool.server_id == server_id).first()
    if not tool:
        raise HTTPException(status_code=404, detail="Tool not found")
    if not tool.is_active:
        raise HTTPException(status_code=400, detail="Tool is not active")

    if data.tool_name and data.tool_name != tool.name:
        raise HTTPException(status_code=400, detail="tool_name does not match tool_id")

    tool_name = data.tool_name or tool.name

    from app.mcp.executor import MCPExecutor, MCPPermissionError
    executor = MCPExecutor(db)

    try:
        result = executor.execute_sync(
            server_id=server_id,
            tool_name=tool_name,
            input_params=data.input_params,
            agent_id=data.agent_id,
            timeout=data.timeout,
        )
        return MCPExecuteResponse(**result)
    except MCPPermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# --- File Logs ---

@router.get("/file-logs", response_model=list[dict])
def list_file_logs(db: Session = Depends(get_db)):
    logs = db.query(FileOperationLog).order_by(FileOperationLog.timestamp.desc()).limit(100).all()
    return [{"id": l.id, "op": l.operation, "path": l.file_path, "time": str(l.timestamp)} for l in logs]
