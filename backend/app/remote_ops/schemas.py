from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict

from app.remote_ops.models import AuthType, CommandStatus, SessionType


class RemoteHostCreate(BaseModel):
    name: str
    host: str
    port: int = 22
    username: str
    ssh_key_path: Optional[str] = None
    password: Optional[str] = None
    credential_id: Optional[str] = None
    project_id: Optional[str] = None
    is_active: bool = True


class RemoteHostResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    host: str
    port: int
    username: str
    ssh_key_path: Optional[str]
    credential_id: Optional[str]
    project_id: Optional[str]
    is_active: bool
    created_at: datetime


class ConnectionTestResult(BaseModel):
    ok: bool
    detail: str
    stdout: Optional[str] = None


class CommandRunCreate(BaseModel):
    host_id: str
    command: str
    agent_run_id: Optional[str] = None


class CommandRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    host_id: str
    agent_run_id: Optional[str]
    command: str
    status: CommandStatus
    exit_code: Optional[int]
    stdout: Optional[str]
    stderr: Optional[str]
    started_at: datetime
    finished_at: Optional[datetime]


class AllowlistedCommandResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    pattern: str
    description: Optional[str]


class CommandResult(BaseModel):
    exit_code: int
    stdout: str
    stderr: str


class SSHHostSummary(BaseModel):
    host_id: str
    name: str
    host: str
    port: int
    is_active: bool
    connection_ok: Optional[bool] = None
    connection_detail: Optional[str] = None


class SSHCredentialCreate(BaseModel):
    name: str
    auth_type: AuthType
    username: str
    private_key: Optional[str] = None
    password: Optional[str] = None


class SSHCredentialResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    auth_type: AuthType
    username: str
    created_at: datetime


class SessionRecordCreate(BaseModel):
    host_id: str
    command: str
    session_type: SessionType = SessionType.command


class SessionRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    host_id: str
    command: str
    stdout: Optional[str]
    stderr: Optional[str]
    exit_code: Optional[int]
    session_type: SessionType
    started_at: datetime
    finished_at: Optional[datetime]


class FileEntry(BaseModel):
    name: str
    path: str
    is_dir: bool
    size: int


class ScriptRunRequest(BaseModel):
    host_id: str
    script_content: str
    timeout: int = 60


class ScriptRunResponse(BaseModel):
    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool = False


class FileWriteRequest(BaseModel):
    path: str
    content: str


class FileEnsureResponse(BaseModel):
    project_id: str
    path: str
