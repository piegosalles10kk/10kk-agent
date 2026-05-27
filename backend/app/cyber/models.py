import enum
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Column, DateTime, Enum, ForeignKey, String, Text, JSON, Integer, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

class IncidentSeverity(str, enum.Enum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"

class IncidentStatus(str, enum.Enum):
    open = "open"
    investigating = "investigating"
    mitigated = "mitigated"
    resolved = "resolved"
    false_positive = "false_positive"

class CyberIncident(Base):
    __tablename__ = "cyber_incidents"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    title: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    
    severity: Mapped[IncidentSeverity] = mapped_column(Enum(IncidentSeverity), default=IncidentSeverity.medium)
    status: Mapped[IncidentStatus] = mapped_column(Enum(IncidentStatus), default=IncidentStatus.open)
    
    source: Mapped[str] = mapped_column(String) # e.g. "SIEM", "Agent Audit", "Manual"
    affected_asset: Mapped[str] = mapped_column(String, nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    resolved_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)

class VulnerabilityReport(Base):
    __tablename__ = "vulnerability_reports"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    agent_id: Mapped[str] = mapped_column(String, ForeignKey("agents.id"), nullable=True)
    
    target_type: Mapped[str] = mapped_column(String) # code, infra, dependency
    target_name: Mapped[str] = mapped_column(String)
    
    vulnerability_details: Mapped[dict] = mapped_column(JSON, default=dict)
    remediation_steps: Mapped[str] = mapped_column(Text, nullable=True)
    
    risk_score: Mapped[int] = mapped_column(Integer, default=0) # 0-100
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class SecurityPolicy(Base):
    __tablename__ = "security_policies"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String, nullable=False)
    rule_type: Mapped[str] = mapped_column(String)  # allowlist, blocklist, threshold
    config_json: Mapped[dict] = mapped_column(JSON, default=dict)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class FindingSeverity(str, enum.Enum):
    critical = "critical"
    high = "high"
    medium = "medium"
    low = "low"
    info = "info"


class RunStatus(str, enum.Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"


class MitigationStatus(str, enum.Enum):
    open = "open"
    in_progress = "in_progress"
    resolved = "resolved"


class ScannerType(str, enum.Enum):
    zap = "zap"
    openvas = "openvas"


class ScanJobStatus(str, enum.Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"


class ScannerConfig(Base):
    __tablename__ = "scanner_configs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String, nullable=False)
    scanner_type: Mapped[ScannerType] = mapped_column(Enum(ScannerType))
    base_url: Mapped[str] = mapped_column(String, nullable=False)
    api_key: Mapped[str] = mapped_column(String, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    scan_jobs: Mapped[list["ScanJob"]] = relationship(back_populates="scanner_config")
    red_team_runs: Mapped[list["RedTeamRun"]] = relationship(back_populates="scanner_config")


class SecurityScope(Base):
    __tablename__ = "security_scopes"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    targets: Mapped[list["AuthorizedTarget"]] = relationship(back_populates="scope", cascade="all, delete-orphan")
    red_team_runs: Mapped[list["RedTeamRun"]] = relationship(back_populates="scope")


class AuthorizedTarget(Base):
    __tablename__ = "authorized_targets"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    scope_id: Mapped[str] = mapped_column(String, ForeignKey("security_scopes.id"), nullable=False)
    target_type: Mapped[str] = mapped_column(String)  # host, url, codebase, api
    target_value: Mapped[str] = mapped_column(String, nullable=False)
    notes: Mapped[str] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    scope: Mapped[SecurityScope] = relationship(back_populates="targets")


class RedTeamRun(Base):
    __tablename__ = "red_team_runs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    scope_id: Mapped[str] = mapped_column(String, ForeignKey("security_scopes.id"), nullable=False)
    scanner_config_id: Mapped[str] = mapped_column(String, ForeignKey("scanner_configs.id"), nullable=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[RunStatus] = mapped_column(Enum(RunStatus), default=RunStatus.pending)
    findings_count: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    scope: Mapped[SecurityScope] = relationship(back_populates="red_team_runs")
    scanner_config: Mapped["ScannerConfig"] = relationship(back_populates="red_team_runs")
    findings: Mapped[list["SecurityFinding"]] = relationship(back_populates="red_team_run")


class SecurityFinding(Base):
    __tablename__ = "security_findings"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    red_team_run_id: Mapped[str] = mapped_column(String, ForeignKey("red_team_runs.id"), nullable=True)
    blue_team_run_id: Mapped[str] = mapped_column(String, ForeignKey("blue_team_runs.id"), nullable=True)
    severity: Mapped[FindingSeverity] = mapped_column(Enum(FindingSeverity), default=FindingSeverity.medium)
    title: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    affected_target: Mapped[str] = mapped_column(String, nullable=True)
    cve_id: Mapped[str] = mapped_column(String, nullable=True)
    cwe_id: Mapped[str] = mapped_column(String, nullable=True)
    source: Mapped[str] = mapped_column(String, nullable=True)
    auto_incident_created: Mapped[bool] = mapped_column(Boolean, default=False)
    incident_id: Mapped[str] = mapped_column(String, ForeignKey("cyber_incidents.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    red_team_run: Mapped["RedTeamRun"] = relationship(back_populates="findings")
    blue_team_run: Mapped["BlueTeamRun"] = relationship(back_populates="findings")
    mitigation_tasks: Mapped[list["MitigationTask"]] = relationship(back_populates="finding", cascade="all, delete-orphan")


class BlueTeamRun(Base):
    __tablename__ = "blue_team_runs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[RunStatus] = mapped_column(Enum(RunStatus), default=RunStatus.pending)
    findings_analyzed: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    findings: Mapped[list["SecurityFinding"]] = relationship(back_populates="blue_team_run")


class ScanJob(Base):
    __tablename__ = "scan_jobs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    scanner_config_id: Mapped[str] = mapped_column(String, ForeignKey("scanner_configs.id"), nullable=False)
    target_id: Mapped[str] = mapped_column(String, ForeignKey("authorized_targets.id"), nullable=True)
    status: Mapped[ScanJobStatus] = mapped_column(Enum(ScanJobStatus), default=ScanJobStatus.pending)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    findings_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    scanner_config: Mapped["ScannerConfig"] = relationship(back_populates="scan_jobs")


class MitigationTask(Base):
    __tablename__ = "mitigation_tasks"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    finding_id: Mapped[str] = mapped_column(String, ForeignKey("security_findings.id"), nullable=False)
    title: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    assignee_agent_id: Mapped[str] = mapped_column(String, nullable=True)
    status: Mapped[MitigationStatus] = mapped_column(Enum(MitigationStatus), default=MitigationStatus.open)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    resolved_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)

    finding: Mapped[SecurityFinding] = relationship(back_populates="mitigation_tasks")


class RiskReport(Base):
    __tablename__ = "risk_reports"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    total_findings: Mapped[int] = mapped_column(Integer, default=0)
    critical_count: Mapped[int] = mapped_column(Integer, default=0)
    high_count: Mapped[int] = mapped_column(Integer, default=0)
    medium_count: Mapped[int] = mapped_column(Integer, default=0)
    low_count: Mapped[int] = mapped_column(Integer, default=0)
    risk_score: Mapped[int] = mapped_column(Integer, default=0)  # 0-100
    recommendations: Mapped[list] = mapped_column(JSON, default=list)
    generated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
