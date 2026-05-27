from datetime import datetime
from enum import StrEnum
from typing import Optional
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, String, Text, Float
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class BudgetScope(StrEnum):
    company = "company"
    department = "department"
    team = "team"
    agent = "agent"
    workflow = "workflow"
    cron = "cron"


class BudgetPeriodStatus(StrEnum):
    active = "active"
    closed = "closed"


class BudgetAlertLevel(StrEnum):
    soft = "soft"
    hard = "hard"


class CompanyBudget(Base):
    __tablename__ = "company_budgets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), nullable=False)
    weekly_token_limit: Mapped[int] = mapped_column(Integer, nullable=False)
    emergency_reserve_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class BudgetPeriod(Base):
    __tablename__ = "budget_periods"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    company_budget_id: Mapped[str] = mapped_column(ForeignKey("company_budgets.id"), nullable=False)
    label: Mapped[str] = mapped_column(String(80), default="weekly", nullable=False)
    token_limit: Mapped[int] = mapped_column(Integer, nullable=False)
    used_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[BudgetPeriodStatus] = mapped_column(Enum(BudgetPeriodStatus), default=BudgetPeriodStatus.active, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class BudgetAllocation(Base):
    __tablename__ = "budget_allocations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    budget_period_id: Mapped[str] = mapped_column(ForeignKey("budget_periods.id"), nullable=False)
    scope_type: Mapped[BudgetScope] = mapped_column(Enum(BudgetScope), nullable=False)
    scope_id: Mapped[str] = mapped_column(String(36), nullable=False)
    token_limit: Mapped[int] = mapped_column(Integer, nullable=False)
    used_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_paused: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class TokenUsageEvent(Base):
    __tablename__ = "token_usage_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), nullable=False)
    department_id: Mapped[str] = mapped_column(ForeignKey("departments.id"), nullable=True)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id"), nullable=True)
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), nullable=True)
    workflow_run_id: Mapped[str] = mapped_column(String(36), nullable=True)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_tokens: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class BudgetDecision(Base):
    __tablename__ = "budget_decisions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), nullable=False)
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    expected_savings_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class BudgetAlert(Base):
    __tablename__ = "budget_alerts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), nullable=False)
    scope_type: Mapped[BudgetScope] = mapped_column(Enum(BudgetScope), nullable=False)
    scope_id: Mapped[str] = mapped_column(String(36), nullable=False)
    level: Mapped[BudgetAlertLevel] = mapped_column(Enum(BudgetAlertLevel), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class BudgetOverride(Base):
    __tablename__ = "budget_overrides"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    extra_tokens: Mapped[int] = mapped_column(Integer, nullable=False)
    approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class AgentPerformanceReview(Base):
    __tablename__ = "agent_performance_reviews"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    token_cost: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    value_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

class FinancialForecast(Base):
    __tablename__ = "financial_forecasts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), nullable=False)
    
    target_period_start: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    estimated_tokens: Mapped[int] = mapped_column(Integer, nullable=False)
    
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0) # 0.0 to 1.0
    growth_factor: Mapped[float] = mapped_column(Float, default=1.0)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

class BusinessInsight(Base):
    __tablename__ = "business_insights"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), nullable=False)
    
    type: Mapped[str] = mapped_column(String(40), nullable=False) # efficiency, cost, growth, risk
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    
    recommended_action: Mapped[str] = mapped_column(Text, nullable=True)
    is_dismissed: Mapped[bool] = mapped_column(Boolean, default=False)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
