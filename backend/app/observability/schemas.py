from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict


class AuditLogCreate(BaseModel):
    actor_id: str
    actor_type: str
    action: str
    resource_type: str
    resource_id: Optional[str] = None
    status: str = "success"
    payload_json: Dict[str, Any] = {}
    ip_address: Optional[str] = None


class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    actor_id: str
    actor_type: str
    action: str
    resource_type: str
    resource_id: Optional[str]
    status: str
    payload_json: Dict[str, Any]
    ip_address: Optional[str]
    created_at: datetime


class SystemMetricCreate(BaseModel):
    name: str
    value: float
    unit: Optional[str] = None


class SystemMetricResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    value: float
    unit: Optional[str]
    timestamp: datetime


class AgentMetricCreate(BaseModel):
    agent_id: str
    tasks_completed: int = 0
    tokens_used: int = 0
    success_rate: float = 0.0
    period_start: Optional[datetime] = None
    period_end: Optional[datetime] = None


class AgentMetricResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    agent_id: str
    tasks_completed: int
    tokens_used: int
    success_rate: float
    period_start: datetime
    period_end: datetime


class DashboardResponse(BaseModel):
    agents_total: int
    agents_active: int
    audit_logs_today: int
    system_metrics_latest: List[Dict[str, Any]]
    incidents_open: int
    budget_alerts_active: int
    scheduler_jobs_active: int
    mcp_servers_active: int
    rag_indexes_active: int
    hire_requests_pending: int
    vulnerabilities_critical: int
    policies_active: int
