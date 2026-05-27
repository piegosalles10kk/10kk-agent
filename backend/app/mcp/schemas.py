from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict
from app.mcp.models import MCPPermissionLevel, PatchStatus


class MCPServerCreate(BaseModel):
    name: str
    command: str
    args: List[str] = []
    env: Dict[str, str] = {}
    is_active: bool = True


class MCPServerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    command: str
    args: List[str]
    env: Dict[str, str]
    is_active: bool
    created_at: datetime


class MCPToolCreate(BaseModel):
    server_id: str
    name: str
    description: str = ""
    input_schema: Dict[str, Any] = {}
    is_sensitive: bool = False
    requires_approval: bool = False
    is_active: bool = True


class MCPToolResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    server_id: str
    name: str
    description: str
    input_schema: Dict[str, Any]
    is_sensitive: bool
    requires_approval: bool
    is_active: bool
    created_at: datetime


class MCPToolPermissionCreate(BaseModel):
    agent_id: Optional[str] = None
    permission_level: MCPPermissionLevel = MCPPermissionLevel.read_only
    granted_by: str = "system"


class MCPToolPermissionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    tool_id: str
    agent_id: Optional[str]
    permission_level: MCPPermissionLevel
    granted_by: str
    is_active: bool
    created_at: datetime


class PatchRequestCreate(BaseModel):
    agent_run_id: str
    file_path: str
    diff_content: str


class PatchRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    agent_run_id: str
    file_path: str
    diff_content: str
    status: PatchStatus
    created_at: datetime
    decided_at: Optional[datetime]


class PatchReviewCreate(BaseModel):
    decision: str
    comment: Optional[str] = None
