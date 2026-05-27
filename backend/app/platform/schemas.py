from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class PlatformChatMessageCreate(BaseModel):
    organization_id: Optional[str] = None
    model_id: Optional[str] = None
    content: str


class PlatformChatMessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    organization_id: Optional[str]
    role: str
    content: str
    tokens_used: Optional[int] = None
    created_at: datetime


class PlatformSettingsRead(BaseModel):
    manager_model_id: Optional[str] = None


class PlatformSettingsUpdate(BaseModel):
    manager_model_id: Optional[str] = None


class ModelPlanRequest(BaseModel):
    monthly_budget_brl: float = 50.0
    expected_monthly_tokens_per_agent: int = 500_000
    performance_bias: str = "balanced"


class AgentModelRecommendation(BaseModel):
    agent_id: str
    agent_name: str
    role_name: str
    team_name: str
    current_model_id: Optional[str]
    recommended_model_id: Optional[str]
    recommended_model_name: Optional[str]
    expected_monthly_cost_brl: float
    performance_tier: str
    reason: str


class ModelPlanResponse(BaseModel):
    organization_id: str
    monthly_budget_brl: float
    expected_total_cost_brl: float
    recommendations: list[AgentModelRecommendation]
    warnings: list[str] = []


class ApplyModelPlanRequest(ModelPlanRequest):
    pass
