from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict

from app.bootstrap.models import BlueprintStatus, BootstrapRunStatus, OnboardingStatus


class OnboardingSessionCreate(BaseModel):
    user_context: Dict[str, Any] = {}


class OnboardingSessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    status: OnboardingStatus
    user_context: Dict[str, Any]
    created_at: datetime
    completed_at: Optional[datetime]


class OnboardingMessageCreate(BaseModel):
    role: str  # user, assistant, system
    content: str


class OnboardingMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    session_id: str
    role: str
    content: str
    created_at: datetime


class OnboardingChatRequest(BaseModel):
    message: str


class OnboardingChatResponse(BaseModel):
    type: str
    message: str
    blueprint_ready: bool = False
    collected_data: Dict[str, Any] = {}
    blueprint_id: Optional[str] = None


class CompanyBlueprintCreate(BaseModel):
    org_name: str
    description: Optional[str] = None
    departments: List[Dict[str, Any]] = []
    goals: List[str] = []


class CompanyBlueprintResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    session_id: Optional[str]
    status: BlueprintStatus
    org_name: str
    description: Optional[str]
    departments: List[Dict[str, Any]]
    goals: List[str]
    created_at: datetime
    approved_at: Optional[datetime]


class CompanyBlueprintDiagramCreate(BaseModel):
    diagram_type: str = "mermaid"
    content: str


class CompanyBlueprintDiagramResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    blueprint_id: str
    diagram_type: str
    content: str
    created_at: datetime


class CompanyBootstrapRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    blueprint_id: str
    status: BootstrapRunStatus
    entities_created: Dict[str, Any]
    errors: List[str]
    started_at: Optional[datetime]
    finished_at: Optional[datetime]
    created_at: datetime


class ModelOptimizationRunCreate(BaseModel):
    session_id: Optional[str] = None
    optimization_type: str = "routing"
    before_config: Dict[str, Any] = {}
    after_config: Dict[str, Any] = {}


class ModelOptimizationRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    session_id: Optional[str]
    optimization_type: str
    before_config: Dict[str, Any]
    after_config: Dict[str, Any]
    status: BootstrapRunStatus
    created_at: datetime


class GenerateBlueprintRequest(BaseModel):
    company_description: str
    goals: List[str] = []


class BootstrapStatusResponse(BaseModel):
    needs_onboarding: bool
    has_llm: bool
    org_count: int
    agent_count: int
