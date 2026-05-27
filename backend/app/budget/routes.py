from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.budget.models import (
    BudgetAlert,
    BudgetAlertLevel,
    BudgetAllocation,
    BudgetDecision,
    BudgetOverride,
    BudgetPeriod,
    BudgetScope,
    BusinessInsight,
    CompanyBudget,
    FinancialForecast,
    TokenUsageEvent,
)
from app.budget.schemas import (
    BudgetAllocationCreate, BudgetAllocationRead,
    BudgetCheckRead, BudgetCheckRequest, BudgetDashboardRead,
    BudgetDecisionCreate, BudgetDecisionRead,
    BudgetOverrideCreate,
    BudgetPeriodRead,
    BusinessInsightResponse,
    CompanyBudgetCreate, CompanyBudgetRead,
    FinancialForecastResponse,
    TokenUsageCreate, TokenUsageRead,
    BudgetAlertRead,
)
from app.database import get_db
from app.organization.models import Agent, Department, Organization, Team

router = APIRouter(prefix="/api/budget", tags=["budget"])


def require(db: Session, model, entity_id: str, name: str):
    entity = db.get(model, entity_id)
    if not entity:
        raise HTTPException(status_code=404, detail=f"{name} not found")
    return entity


def active_period_for_org(db: Session, organization_id: str) -> BudgetPeriod | None:
    return db.scalar(
        select(BudgetPeriod)
        .join(CompanyBudget, BudgetPeriod.company_budget_id == CompanyBudget.id)
        .where(CompanyBudget.organization_id == organization_id, BudgetPeriod.status == "active")
        .order_by(BudgetPeriod.created_at.desc())
    )


def find_allocation(db: Session, period_id: str, scope_type: BudgetScope, scope_id: str) -> BudgetAllocation | None:
    return db.scalar(
        select(BudgetAllocation).where(
            BudgetAllocation.budget_period_id == period_id,
            BudgetAllocation.scope_type == scope_type,
            BudgetAllocation.scope_id == scope_id,
        )
    )


def create_alert_if_needed(db: Session, organization_id: str, allocation: BudgetAllocation) -> None:
    if allocation.token_limit <= 0:
        return
    usage = allocation.used_tokens / allocation.token_limit
    if usage >= 1:
        level = BudgetAlertLevel.hard
    elif usage >= 0.8:
        level = BudgetAlertLevel.soft
    else:
        return
    existing = db.scalar(
        select(BudgetAlert).where(
            BudgetAlert.organization_id == organization_id,
            BudgetAlert.scope_type == allocation.scope_type,
            BudgetAlert.scope_id == allocation.scope_id,
            BudgetAlert.level == level,
        )
    )
    if not existing:
        db.add(
            BudgetAlert(
                organization_id=organization_id,
                scope_type=allocation.scope_type,
                scope_id=allocation.scope_id,
                level=level,
                message=f"{allocation.scope_type.value} budget reached {int(usage * 100)}%",
            )
        )


@router.post("/company-budgets", response_model=CompanyBudgetRead, status_code=201)
def create_company_budget(payload: CompanyBudgetCreate, db: Session = Depends(get_db)):
    require(db, Organization, payload.organization_id, "Organization")
    budget = CompanyBudget(**payload.model_dump())
    db.add(budget)
    db.flush()
    db.add(
        BudgetPeriod(
            company_budget_id=budget.id,
            token_limit=payload.weekly_token_limit,
            label="weekly",
        )
    )
    db.commit()
    db.refresh(budget)
    return budget


@router.get("/company-budgets", response_model=list[CompanyBudgetRead])
@router.get("/entries", response_model=list[CompanyBudgetRead])
def list_company_budgets(db: Session = Depends(get_db)):
    return db.scalars(select(CompanyBudget).order_by(CompanyBudget.created_at)).all()


@router.get("/periods", response_model=list[BudgetPeriodRead])
def list_budget_periods(db: Session = Depends(get_db)):
    return db.scalars(select(BudgetPeriod).order_by(BudgetPeriod.created_at)).all()


@router.post("/allocations", response_model=BudgetAllocationRead, status_code=201)
def create_budget_allocation(payload: BudgetAllocationCreate, db: Session = Depends(get_db)):
    require(db, BudgetPeriod, payload.budget_period_id, "Budget period")
    allocation = BudgetAllocation(**payload.model_dump())
    db.add(allocation)
    db.commit()
    db.refresh(allocation)
    return allocation


@router.get("/allocations", response_model=list[BudgetAllocationRead])
def list_budget_allocations(db: Session = Depends(get_db)):
    return db.scalars(select(BudgetAllocation).order_by(BudgetAllocation.created_at)).all()


@router.post("/token-usage-events", response_model=TokenUsageRead, status_code=201)
def create_token_usage(payload: TokenUsageCreate, db: Session = Depends(get_db)):
    require(db, Organization, payload.organization_id, "Organization")
    total = payload.input_tokens + payload.output_tokens
    if payload.agent_id:
        agent = require(db, Agent, payload.agent_id, "Agent")
        payload.team_id = payload.team_id or agent.team_id
        payload.department_id = payload.department_id or agent.team.department_id
    elif payload.team_id:
        team = require(db, Team, payload.team_id, "Team")
        payload.department_id = payload.department_id or team.department_id
    elif payload.department_id:
        require(db, Department, payload.department_id, "Department")

    event = TokenUsageEvent(**payload.model_dump(), total_tokens=total)
    db.add(event)
    period = active_period_for_org(db, payload.organization_id)
    if period:
        period.used_tokens += total
        scopes = [
            (BudgetScope.company, payload.organization_id),
            (BudgetScope.department, payload.department_id),
            (BudgetScope.team, payload.team_id),
            (BudgetScope.agent, payload.agent_id),
        ]
        for scope_type, scope_id in scopes:
            if not scope_id:
                continue
            allocation = find_allocation(db, period.id, scope_type, scope_id)
            if allocation:
                allocation.used_tokens += total
                create_alert_if_needed(db, payload.organization_id, allocation)
    db.commit()
    db.refresh(event)
    return event


@router.get("/token-usage-events", response_model=list[TokenUsageRead])
def list_token_usage(db: Session = Depends(get_db)):
    return db.scalars(select(TokenUsageEvent).order_by(TokenUsageEvent.created_at)).all()


@router.post("/check-run", response_model=BudgetCheckRead)
def check_budget_run(payload: BudgetCheckRequest, db: Session = Depends(get_db)):
    period = active_period_for_org(db, payload.organization_id)
    if not period:
        return BudgetCheckRead(allowed=True, reason="No active budget")
    allocation = find_allocation(db, period.id, payload.scope_type, payload.scope_id)
    if not allocation:
        return BudgetCheckRead(allowed=True, reason="No allocation for scope")
    if allocation.is_paused and payload.criticality.lower() != "p0":
        return BudgetCheckRead(allowed=False, reason="Scope paused by budget decision")
    would_use = allocation.used_tokens + payload.requested_tokens
    if would_use > allocation.token_limit and payload.criticality.lower() != "p0":
        return BudgetCheckRead(allowed=False, reason="Hard limit blocks non-critical run")
    if would_use > allocation.token_limit and payload.criticality.lower() == "p0":
        return BudgetCheckRead(allowed=True, reason="P0 can use emergency reserve")
    return BudgetCheckRead(allowed=True, reason="Budget available")


@router.post("/decisions", response_model=BudgetDecisionRead, status_code=201)
def create_budget_decision(payload: BudgetDecisionCreate, db: Session = Depends(get_db)):
    require(db, Organization, payload.organization_id, "Organization")
    decision = BudgetDecision(**payload.model_dump())
    if payload.action.startswith("pause:"):
        allocation_id = payload.action.removeprefix("pause:")
        allocation = db.get(BudgetAllocation, allocation_id)
        if allocation:
            allocation.is_paused = True
    db.add(decision)
    db.commit()
    db.refresh(decision)
    return decision


@router.get("/dashboard/{organization_id}", response_model=BudgetDashboardRead)
def get_budget_dashboard(organization_id: str, db: Session = Depends(get_db)):
    budget = db.scalar(
        select(CompanyBudget).where(CompanyBudget.organization_id == organization_id).order_by(CompanyBudget.created_at.desc())
    )
    if not budget:
        raise HTTPException(status_code=404, detail="Budget not found")
    period = active_period_for_org(db, organization_id)
    used_tokens = period.used_tokens if period else 0
    events = db.scalars(select(TokenUsageEvent).where(TokenUsageEvent.organization_id == organization_id)).all()
    by_department: dict[str, int] = {}
    by_team: dict[str, int] = {}
    by_agent: dict[str, int] = {}
    for event in events:
        if event.department_id:
            by_department[event.department_id] = by_department.get(event.department_id, 0) + event.total_tokens
        if event.team_id:
            by_team[event.team_id] = by_team.get(event.team_id, 0) + event.total_tokens
        if event.agent_id:
            by_agent[event.agent_id] = by_agent.get(event.agent_id, 0) + event.total_tokens
    limit = budget.weekly_token_limit
    return BudgetDashboardRead(
        organization_id=organization_id,
        weekly_token_limit=limit,
        used_tokens=used_tokens,
        remaining_tokens=max(limit - used_tokens, 0),
        usage_percent=round((used_tokens / limit) * 100, 2) if limit else 0,
        usage_by_department=by_department,
        usage_by_team=by_team,
        usage_by_agent=by_agent,
    )


@router.get("/forecasts", response_model=list[FinancialForecastResponse])
def list_forecasts(db: Session = Depends(get_db)):
    return db.scalars(select(FinancialForecast).order_by(FinancialForecast.target_period_start.desc())).all()


@router.get("/insights", response_model=list[BusinessInsightResponse])
def list_insights(db: Session = Depends(get_db)):
    return db.scalars(select(BusinessInsight).where(BusinessInsight.is_dismissed == False)).all()
