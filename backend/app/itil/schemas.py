from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel
from app.itil.models import (
    IncidentStatus, IncidentPriority, IncidentSeverity,
    ChangeRequestStatus, ChangeRisk, ServiceRequestStatus,
    RunbookTrigger, OperationalSeverity, ProblemStatus, SLAPriority,
)


class IncidentCommentCreate(BaseModel):
    author_name: str = "Humano"
    author_type: str = "human"
    content: str


class IncidentCommentResponse(BaseModel):
    id: str
    incident_id: str
    author_name: str
    author_type: str
    content: str
    created_at: datetime
    model_config = {"from_attributes": True}


class IncidentEvidenceCreate(BaseModel):
    submitted_by: str = "Sistema"
    evidence_type: str = "log"
    title: str = ""
    content: str


class IncidentEvidenceResponse(BaseModel):
    id: str
    incident_id: str
    submitted_by: str
    evidence_type: str
    title: str
    content: str
    created_at: datetime
    model_config = {"from_attributes": True}


class IncidentCreate(BaseModel):
    title: str
    description: str = ""
    priority: IncidentPriority = IncidentPriority.p2
    severity: IncidentSeverity = IncidentSeverity.medium
    organization_id: Optional[str] = None
    workflow_run_id: Optional[str] = None
    requester_name: Optional[str] = None
    source: str = "manual"


class IncidentUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[IncidentStatus] = None
    priority: Optional[IncidentPriority] = None
    severity: Optional[IncidentSeverity] = None
    assigned_department_id: Optional[str] = None
    assigned_team_id: Optional[str] = None
    assigned_agent_id: Optional[str] = None


class IncidentResponse(BaseModel):
    id: str
    title: str
    description: str
    status: IncidentStatus
    priority: IncidentPriority
    severity: IncidentSeverity
    organization_id: Optional[str]
    workflow_run_id: Optional[str]
    assigned_department_id: Optional[str] = None
    assigned_team_id: Optional[str] = None
    assigned_agent_id: Optional[str] = None
    requester_name: Optional[str] = None
    source: str = "manual"
    created_at: datetime
    resolved_at: Optional[datetime]
    comments: list[IncidentCommentResponse] = []
    evidence: list[IncidentEvidenceResponse] = []
    model_config = {"from_attributes": True}


class ChangeRequestCreate(BaseModel):
    title: str
    description: str = ""
    risk_level: ChangeRisk = ChangeRisk.low
    organization_id: Optional[str] = None
    implementation_notes: str = ""


class ChangeRequestUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[ChangeRequestStatus] = None
    risk_level: Optional[ChangeRisk] = None
    implementation_notes: Optional[str] = None


class ChangeRequestResponse(BaseModel):
    id: str
    title: str
    description: str
    status: ChangeRequestStatus
    risk_level: ChangeRisk
    organization_id: Optional[str]
    implementation_notes: str
    scheduled_at: Optional[datetime]
    implemented_at: Optional[datetime]
    created_at: datetime
    model_config = {"from_attributes": True}


class ServiceRequestCreate(BaseModel):
    title: str
    description: str = ""
    category: str = "general"
    organization_id: Optional[str] = None


class ServiceRequestResponse(BaseModel):
    id: str
    title: str
    description: str
    status: ServiceRequestStatus
    category: str
    organization_id: Optional[str]
    created_at: datetime
    model_config = {"from_attributes": True}


class RunbookCreate(BaseModel):
    name: str
    description: str = ""
    trigger_type: RunbookTrigger = RunbookTrigger.manual
    organization_id: Optional[str] = None


class RunbookStepCreate(BaseModel):
    step_order: int
    action_type: str
    config: dict = {}
    description: str = ""


class RunbookStepResponse(BaseModel):
    id: str
    runbook_id: str
    step_order: int
    action_type: str
    config: dict
    description: str
    created_at: datetime
    model_config = {"from_attributes": True}


class RunbookResponse(BaseModel):
    id: str
    name: str
    description: str
    trigger_type: RunbookTrigger
    organization_id: Optional[str]
    is_active: bool
    created_at: datetime
    steps: list[RunbookStepResponse] = []
    model_config = {"from_attributes": True}


class PostmortemCreate(BaseModel):
    incident_id: Optional[str] = None
    title: str
    summary: str = ""
    root_cause: str = ""
    action_items: list[Any] = []
    timeline: str = ""


class PostmortemResponse(BaseModel):
    id: str
    incident_id: Optional[str]
    title: str
    summary: str
    root_cause: str
    action_items: list
    timeline: str
    created_at: datetime
    model_config = {"from_attributes": True}


class OperationalEventCreate(BaseModel):
    event_type: str
    source: str = "system"
    description: str
    severity: OperationalSeverity = OperationalSeverity.info
    organization_id: Optional[str] = None


class OperationalEventResponse(BaseModel):
    id: str
    event_type: str
    source: str
    description: str
    severity: OperationalSeverity
    organization_id: Optional[str]
    created_at: datetime
    model_config = {"from_attributes": True}


class ProblemCreate(BaseModel):
    title: str
    description: str = ""
    root_cause: str = ""
    workaround: str = ""
    organization_id: Optional[str] = None
    related_incident_ids: list[str] = []


class ProblemUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[ProblemStatus] = None
    root_cause: Optional[str] = None
    workaround: Optional[str] = None
    related_incident_ids: Optional[list[str]] = None


class ProblemResponse(BaseModel):
    id: str
    title: str
    description: str
    status: ProblemStatus
    root_cause: str
    workaround: str
    organization_id: Optional[str]
    related_incident_ids: list
    created_at: datetime
    resolved_at: Optional[datetime]
    model_config = {"from_attributes": True}


class SLAPolicyCreate(BaseModel):
    name: str
    priority: SLAPriority = SLAPriority.p2
    response_time_minutes: int = 60
    resolution_time_minutes: int = 480
    escalation_time_minutes: int = 240
    organization_id: Optional[str] = None
    is_active: bool = True


class SLAPolicyResponse(BaseModel):
    id: str
    name: str
    priority: SLAPriority
    response_time_minutes: int
    resolution_time_minutes: int
    escalation_time_minutes: int
    organization_id: Optional[str]
    is_active: bool
    created_at: datetime
    model_config = {"from_attributes": True}


class ITILDashboard(BaseModel):
    incidents_open: int
    changes_pending: int
    service_requests_open: int
    runbooks_active: int
    problems_open: int = 0
    sla_policies_active: int = 0
