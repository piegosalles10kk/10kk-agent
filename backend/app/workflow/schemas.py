from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class GraphCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    organization_id: str


class GraphRead(GraphCreate):
    model_config = ConfigDict(from_attributes=True)

    id: str
    created_at: datetime | None = None
    updated_at: datetime | None = None


class GraphUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    organization_id: str | None = None


class GraphVersionCreate(BaseModel):
    snapshot: dict


class GraphVersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    graph_id: str
    version: int
    snapshot: dict


class WorkflowRunCreate(BaseModel):
    graph_version_id: str
    start_node_id: str | None = None


class WorkflowRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    graph_version_id: str
    status: str
    result: str


class AgentRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workflow_run_id: str
    agent_id: str | None
    status: str
    input: str
    output: str


class ToolCallRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workflow_run_id: str
    agent_run_id: str | None
    tool_name: str
    status: str
    input: dict
    output: dict


class ExecutionEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workflow_run_id: str
    agent_run_id: str | None
    event_type: str
    message: str


class WorkflowRunDetail(WorkflowRunRead):
    agent_runs: list[AgentRunRead]
    tool_calls: list[ToolCallRead]
    execution_events: list[ExecutionEventRead]


class GraphValidationResult(BaseModel):
    is_valid: bool
    errors: list[str] = []
    warnings: list[str] = []
    orphan_nodes: list[str] = []
    has_cycles: bool = False
    has_start_node: bool = False
    has_end_node: bool = False


class CanvasNodeChange(BaseModel):
    id: str
    type: str = "agent"
    data: dict = {}
    position: dict | None = None
    operation: str = "create"


class CanvasEdgeChange(BaseModel):
    id: str
    source: str
    target: str
    condition: dict | None = None
    operation: str = "create"


class CanvasSyncRequest(BaseModel):
    nodes: list[CanvasNodeChange] = []
    edges: list[CanvasEdgeChange] = []
    etag: str | None = None
