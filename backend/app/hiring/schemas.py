from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict

from app.hiring.models import FactoryRunStatus, HiringStatus, SuspensionStatus


# --- Candidates ---

class AgentCandidateCreate(BaseModel):
    name: str
    role: str
    profile_data: Dict[str, Any] = {}
    estimated_cost_score: int = 50


class AgentCandidateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    role: str
    profile_data: Dict[str, Any]
    estimated_cost_score: int
    created_at: datetime


# --- Hire Requests ---

class HireRequestCreate(BaseModel):
    candidate_id: str
    justification: str
    requested_by: Optional[str] = None


class HireRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    candidate_id: str
    justification: str
    status: HiringStatus
    requested_by: Optional[str]
    created_at: datetime
    processed_at: Optional[datetime]


# --- Fire Requests ---

class FireRequestCreate(BaseModel):
    agent_id: str
    justification: str
    performance_data: Dict[str, Any] = {}


class FireRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    agent_id: str
    justification: str
    status: HiringStatus
    performance_data: Dict[str, Any]
    created_at: datetime
    processed_at: Optional[datetime]


# --- Agent Suspensions ---

class AgentSuspensionCreate(BaseModel):
    agent_id: str
    reason: str
    suspended_by: Optional[str] = None


class AgentSuspensionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    agent_id: str
    reason: str
    suspended_by: Optional[str]
    status: SuspensionStatus
    started_at: datetime
    lifted_at: Optional[datetime]
    created_at: datetime


# --- Department Proposals ---

class DepartmentProposalCreate(BaseModel):
    name: str
    description: Optional[str] = None
    proposed_by: Optional[str] = None
    headcount_target: int = 1
    budget_estimate: float = 0


class DepartmentProposalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: Optional[str]
    proposed_by: Optional[str]
    status: HiringStatus
    headcount_target: int
    budget_estimate: float
    created_at: datetime
    decided_at: Optional[datetime]


# --- Capacity Reports ---

class CapacityReportCreate(BaseModel):
    department: Optional[str] = None
    agent_count_current: int = 0
    agent_count_needed: int = 0
    utilization_rate: float = 0
    notes: Optional[str] = None


class CapacityReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    department: Optional[str]
    agent_count_current: int
    agent_count_needed: int
    utilization_rate: float
    notes: Optional[str]
    generated_at: datetime
    created_at: datetime


# --- Bottleneck Reports ---

class BottleneckReportCreate(BaseModel):
    department: Optional[str] = None
    bottleneck_type: str
    description: str
    severity: str = "medium"
    affected_agents: List[str] = []


class BottleneckReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    department: Optional[str]
    bottleneck_type: str
    description: str
    severity: str
    affected_agents: List[str]
    created_at: datetime


# --- Agent Factory Runs ---

class AgentFactoryRunCreate(BaseModel):
    template_name: str
    config_json: Dict[str, Any] = {}


class AgentFactoryRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    template_name: str
    config_json: Dict[str, Any]
    agents_created: int
    status: FactoryRunStatus
    started_at: Optional[datetime]
    finished_at: Optional[datetime]
    created_at: datetime
