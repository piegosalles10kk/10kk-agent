import enum
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class PatchStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    applied = "applied"
    rejected = "rejected"


class MCPPermissionLevel(str, enum.Enum):
    read_only = "read_only"
    read_write = "read_write"
    execute = "execute"
    admin = "admin"


class MCPServer(Base):
    __tablename__ = "mcp_servers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    command: Mapped[str] = mapped_column(String(500), nullable=False)
    args: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    env: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    tools: Mapped[list["MCPTool"]] = relationship(back_populates="server", cascade="all, delete-orphan")


class MCPTool(Base):
    __tablename__ = "mcp_tools"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    server_id: Mapped[str] = mapped_column(String(36), ForeignKey("mcp_servers.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    input_schema: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    is_sensitive: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    server: Mapped[MCPServer] = relationship(back_populates="tools")
    permissions: Mapped[list["MCPToolPermission"]] = relationship(back_populates="tool", cascade="all, delete-orphan")


class MCPToolPermission(Base):
    __tablename__ = "mcp_tool_permissions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tool_id: Mapped[str] = mapped_column(String(36), ForeignKey("mcp_tools.id"), nullable=False)
    agent_id: Mapped[str] = mapped_column(String(36), ForeignKey("agents.id"), nullable=True)
    permission_level: Mapped[MCPPermissionLevel] = mapped_column(
        Enum(MCPPermissionLevel), default=MCPPermissionLevel.read_only, nullable=False
    )
    granted_by: Mapped[str] = mapped_column(String(160), default="system", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    tool: Mapped[MCPTool] = relationship(back_populates="permissions")

class FileOperationLog(Base):
    __tablename__ = "file_operation_logs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    agent_run_id: Mapped[str] = mapped_column(String, ForeignKey("agent_runs.id"), nullable=True)
    
    operation: Mapped[str] = mapped_column(String) # read, write, list, patch
    file_path: Mapped[str] = mapped_column(String)
    content_summary: Mapped[str] = mapped_column(Text, nullable=True)
    
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class PatchRequest(Base):
    __tablename__ = "patch_requests"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    agent_run_id: Mapped[str] = mapped_column(String, ForeignKey("agent_runs.id"))
    
    file_path: Mapped[str] = mapped_column(String, nullable=False)
    diff_content: Mapped[str] = mapped_column(Text, nullable=False)
    
    status: Mapped[PatchStatus] = mapped_column(Enum(PatchStatus), default=PatchStatus.pending)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    decided_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    
    reviews = relationship("PatchReview", back_populates="patch_request")

class PatchReview(Base):
    __tablename__ = "patch_reviews"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    patch_request_id: Mapped[str] = mapped_column(String, ForeignKey("patch_requests.id"))
    
    reviewer_id: Mapped[str] = mapped_column(String, nullable=True) # ID do humano
    decision: Mapped[str] = mapped_column(String) # approved, rejected
    comment: Mapped[str] = mapped_column(Text, nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    patch_request = relationship("PatchRequest", back_populates="reviews")
