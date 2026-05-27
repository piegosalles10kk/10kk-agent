from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, ConfigDict, Field

from app.budget.models import BudgetAlertLevel, BudgetScope

class CompanyBudgetCreate(BaseModel):
    organization_id: str
    weekly_token_limit: int = Field(gt=0)
    emergency_reserve_tokens: int = Field(default=0, ge=0)

class CompanyBudgetRead(CompanyBudgetCreate):
    model_config = ConfigDict(from_attributes=True)
    id: str

class BudgetPeriodRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    company_budget_id: str
    label: str
    token_limit: int
    used_tokens: int
    status: str

class AgentPerformanceReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    agent_id: str
    summary: str
    token_cost: int
    value_score: int
    created_at: datetime

class FinancialForecastResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    target_period_start: datetime
    estimated_tokens: int
    confidence_score: float
    growth_factor: float
    created_at: datetime

class BusinessInsightResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    type: str
    title: str
    content: str
    recommended_action: Optional[str] = None
    is_dismissed: bool
    created_at: datetime

class BudgetAllocationCreate(BaseModel):
    budget_period_id: str
    scope_type: BudgetScope
    scope_id: str
    token_limit: int = Field(gt=0)

class BudgetAllocationRead(BudgetAllocationCreate):
    model_config = ConfigDict(from_attributes=True)
    id: str
    used_tokens: int
    is_paused: bool

class TokenUsageCreate(BaseModel):
    organization_id: str
    department_id: Optional[str] = None
    team_id: Optional[str] = None
    agent_id: Optional[str] = None
    workflow_run_id: Optional[str] = None
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    reason: str = ""

class TokenUsageRead(TokenUsageCreate):
    model_config = ConfigDict(from_attributes=True)
    id: str
    total_tokens: int

class BudgetDecisionCreate(BaseModel):
    organization_id: str
    action: str = Field(min_length=1, max_length=80)
    reason: str = Field(min_length=1)
    expected_savings_tokens: int = Field(default=0, ge=0)

class BudgetDecisionRead(BudgetDecisionCreate):
    model_config = ConfigDict(from_attributes=True)
    id: str

class BudgetAlertRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    organization_id: str
    scope_type: BudgetScope
    scope_id: str
    level: BudgetAlertLevel
    message: str

class BudgetOverrideCreate(BaseModel):
    organization_id: str
    reason: str
    extra_tokens: int = Field(gt=0)

class BudgetOverrideRead(BudgetOverrideCreate):
    model_config = ConfigDict(from_attributes=True)
    id: str
    approved: bool
    created_at: datetime

class BudgetCheckRequest(BaseModel):
    organization_id: str
    scope_type: BudgetScope
    scope_id: str
    criticality: str = "normal"
    requested_tokens: int = Field(default=0, ge=0)

class BudgetCheckRead(BaseModel):
    allowed: bool
    reason: str

class BudgetDashboardRead(BaseModel):
    organization_id: str
    weekly_token_limit: int
    used_tokens: int
    remaining_tokens: int
    usage_percent: float
    usage_by_department: Dict[str, int]
    usage_by_team: Dict[str, int]
    usage_by_agent: Dict[str, int]
