from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class PipelineTaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    stage_id: Optional[str] = None
    run_id: Optional[str] = None
    project_id: Optional[str] = None
    title: str
    description: Optional[str]
    task_type: str
    task_origin: Optional[str] = "manual"
    assigned_team_id: Optional[str]
    assigned_agent_id: Optional[str]
    human_assignee: Optional[str] = None
    status: str
    output: Optional[str]
    error: Optional[str]
    completed_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime


class PipelineStageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    run_id: str
    stage_type: str
    status: str
    assigned_team_id: Optional[str]
    session_id: Optional[str]
    result_summary: Optional[str]
    human_approval_required: str
    created_at: datetime
    completed_at: Optional[datetime]
    tasks: list[PipelineTaskRead] = []


class PipelineRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    description: str
    pipeline_type: str
    current_stage: Optional[str]
    status: str
    accumulated_context: Optional[str]
    organization_id: Optional[str]
    project_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    stages: list[PipelineStageRead] = []


class PipelineRunCreate(BaseModel):
    title: str
    description: str
    pipeline_type: str = "software"
    organization_id: Optional[str] = None
    project_id: Optional[str] = None


class PipelineTaskCreate(BaseModel):
    title: str
    description: Optional[str] = None
    task_type: str = "feature"
    assigned_team_id: Optional[str] = None
    assigned_agent_id: Optional[str] = None


class AdvancePipelineRequest(BaseModel):
    result_summary: Optional[str] = None
    approved: bool = True


class ClaimTaskRequest(BaseModel):
    agent_id: Optional[str] = None
    human_assignee: Optional[str] = None


class CompleteTaskRequest(BaseModel):
    output: str
    success: bool = True


class TaskStatusUpdateRequest(BaseModel):
    status: str
    output: Optional[str] = None


class TaskBoardItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    stage_id: Optional[str] = None
    run_id: Optional[str] = None
    run_title: str
    stage_type: str
    stage_label: str
    title: str
    description: Optional[str]
    task_type: str
    task_origin: Optional[str] = "manual"
    assigned_team_id: Optional[str]
    assigned_agent_id: Optional[str]
    human_assignee: Optional[str]
    status: str
    output: Optional[str]
    error: Optional[str]
    itil_incident_id: Optional[str] = None
    priority: Optional[str] = None
    severity: Optional[str] = None
    source: Optional[str] = None
    requester_name: Optional[str] = None
    evidence_log: Optional[list] = None
    completed_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime


class StandaloneTaskCreate(BaseModel):
    title: str
    description: Optional[str] = None
    task_type: str = "query"
    task_origin: str = "manual"
    assigned_team_id: Optional[str] = None
    assigned_agent_id: Optional[str] = None
    project_id: Optional[str] = None
    auto_execute: bool = False
