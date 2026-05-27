from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.observability.models import AgentMetric, AuditLog, SystemMetric
from app.observability.schemas import (
    AgentMetricCreate, AgentMetricResponse,
    AuditLogCreate, AuditLogResponse,
    DashboardResponse,
    SystemMetricCreate, SystemMetricResponse,
)

router = APIRouter(prefix="/api/observability", tags=["observability"])


# --- Audit Logs ---

@router.get("/audit", response_model=list[AuditLogResponse])
def list_audit_logs(
    actor_id: Optional[str] = None,
    action: Optional[str] = None,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    q = db.query(AuditLog)
    if actor_id:
        q = q.filter(AuditLog.actor_id == actor_id)
    if action:
        q = q.filter(AuditLog.action == action)
    return q.order_by(AuditLog.created_at.desc()).limit(limit).all()


@router.post("/audit", response_model=AuditLogResponse, status_code=201)
def create_audit_log(data: AuditLogCreate, db: Session = Depends(get_db)):
    log = AuditLog(**data.model_dump())
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


# --- System Metrics ---

@router.get("/metrics/system", response_model=list[SystemMetricResponse])
def list_system_metrics(name: Optional[str] = None, limit: int = 100, db: Session = Depends(get_db)):
    q = db.query(SystemMetric)
    if name:
        q = q.filter(SystemMetric.name == name)
    return q.order_by(SystemMetric.timestamp.desc()).limit(limit).all()


@router.post("/metrics/system", response_model=SystemMetricResponse, status_code=201)
def record_system_metric(data: SystemMetricCreate, db: Session = Depends(get_db)):
    metric = SystemMetric(**data.model_dump())
    db.add(metric)
    db.commit()
    db.refresh(metric)
    return metric


# --- Agent Metrics ---

@router.get("/metrics/agents", response_model=list[AgentMetricResponse])
def list_agent_metrics(agent_id: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(AgentMetric)
    if agent_id:
        q = q.filter(AgentMetric.agent_id == agent_id)
    return q.order_by(AgentMetric.period_end.desc()).all()


@router.post("/metrics/agents", response_model=AgentMetricResponse, status_code=201)
def record_agent_metric(data: AgentMetricCreate, db: Session = Depends(get_db)):
    now = datetime.utcnow()
    payload = data.model_dump()
    if payload["period_start"] is None:
        payload["period_start"] = now
    if payload["period_end"] is None:
        payload["period_end"] = now
    metric = AgentMetric(**payload)
    db.add(metric)
    db.commit()
    db.refresh(metric)
    return metric


# --- Dashboard (Command Center) ---

@router.get("/dashboard", response_model=DashboardResponse)
def get_dashboard(db: Session = Depends(get_db)):
    from app.organization.models import Agent
    from app.cyber.models import CyberIncident, IncidentStatus, VulnerabilityReport
    from app.hiring.models import HireRequest, HiringStatus
    from app.mcp.models import MCPServer
    from app.rag.models import RAGIndex
    from app.scheduler.models import ScheduledJob

    today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)

    agents_total = db.query(Agent).count()
    agents_active = db.query(Agent).filter(Agent.status == "active").count()
    audit_logs_today = db.query(AuditLog).filter(AuditLog.created_at >= today).count()

    # Latest system metrics (one per metric name)
    latest_metrics = []
    seen_names: set = set()
    for metric in db.query(SystemMetric).order_by(SystemMetric.timestamp.desc()).limit(200).all():
        if metric.name not in seen_names:
            seen_names.add(metric.name)
            latest_metrics.append({"name": metric.name, "value": metric.value, "unit": metric.unit})

    incidents_open = db.query(CyberIncident).filter(CyberIncident.status == IncidentStatus.open).count()

    try:
        from app.budget.models import BudgetAlert
        budget_alerts_active = db.query(BudgetAlert).filter(BudgetAlert.is_active == True).count()
    except Exception:
        budget_alerts_active = 0

    scheduler_jobs_active = db.query(ScheduledJob).filter(ScheduledJob.status == "active").count()
    mcp_servers_active = db.query(MCPServer).filter(MCPServer.is_active == True).count()
    rag_indexes_active = db.query(RAGIndex).filter(RAGIndex.is_active == True).count()
    hire_requests_pending = db.query(HireRequest).filter(HireRequest.status == HiringStatus.pending).count()
    vulnerabilities_critical = db.query(VulnerabilityReport).filter(VulnerabilityReport.risk_score >= 80).count()

    try:
        from app.policy.models import GlobalPolicy
        policies_active = db.query(GlobalPolicy).filter(GlobalPolicy.is_active == True).count()
    except Exception:
        policies_active = 0

    return DashboardResponse(
        agents_total=agents_total,
        agents_active=agents_active,
        audit_logs_today=audit_logs_today,
        system_metrics_latest=latest_metrics,
        incidents_open=incidents_open,
        budget_alerts_active=budget_alerts_active,
        scheduler_jobs_active=scheduler_jobs_active,
        mcp_servers_active=mcp_servers_active,
        rag_indexes_active=rag_indexes_active,
        hire_requests_pending=hire_requests_pending,
        vulnerabilities_critical=vulnerabilities_critical,
        policies_active=policies_active,
    )
