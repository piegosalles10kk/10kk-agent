from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class MonitorCreate(BaseModel):
    name: str
    description: Optional[str] = None
    project_id: Optional[str] = None
    log_source: str  # docker | ssh | shell
    connection_config: str  # raw JSON string
    interval_seconds: int = 300
    alert_team_id: Optional[str] = None


class MonitorUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    log_source: Optional[str] = None
    connection_config: Optional[str] = None
    interval_seconds: Optional[int] = None
    alert_team_id: Optional[str] = None
    status: Optional[str] = None


class MonitorRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    monitor_id: str
    ran_at: datetime
    log_snippet: Optional[str]
    anomalies_found: bool
    analysis: Optional[str]
    alerted: bool


class MonitorRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: Optional[str]
    project_id: Optional[str]
    log_source: str
    connection_config: str
    interval_seconds: int
    alert_team_id: Optional[str]
    status: str
    last_run_at: Optional[datetime]
    last_anomaly: Optional[str]
    created_at: datetime
    updated_at: datetime
