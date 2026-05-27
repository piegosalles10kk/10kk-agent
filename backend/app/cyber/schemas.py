from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict

from app.cyber.models import (
    FindingSeverity, IncidentSeverity, IncidentStatus,
    MitigationStatus, RunStatus, ScanJobStatus, ScannerType,
)


# --- Scanner Config ---

class ScannerConfigCreate(BaseModel):
    name: str
    scanner_type: ScannerType
    base_url: str
    api_key: Optional[str] = None
    is_active: bool = True


class ScannerConfigResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    scanner_type: ScannerType
    base_url: str
    is_active: bool
    created_at: datetime


# --- Security Alert ---

class SecurityAlert(BaseModel):
    source: str = ""
    name: str
    risk: str  # High/Medium/Low/Informational
    confidence: Optional[str] = None
    description: Optional[str] = None
    url: Optional[str] = None
    solution: Optional[str] = None
    cwe: Optional[str] = None
    evidence: Optional[str] = None


# --- Scan Result ---

class ScanResult(BaseModel):
    target_url: str
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    alert_count: int = 0
    severity_breakdown: Dict[str, int] = {}


# --- Scan Job ---

class ScanJobCreate(BaseModel):
    scanner_config_id: str
    target_url: str


class ScanJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    scanner_config_id: str
    target_id: Optional[str]
    status: ScanJobStatus
    started_at: Optional[datetime]
    finished_at: Optional[datetime]
    findings_count: int
    created_at: datetime


# --- Incidents ---

class CyberIncidentCreate(BaseModel):
    title: str
    description: Optional[str] = None
    severity: IncidentSeverity = IncidentSeverity.medium
    status: IncidentStatus = IncidentStatus.open
    source: str
    affected_asset: Optional[str] = None


class CyberIncidentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    description: Optional[str]
    severity: IncidentSeverity
    status: IncidentStatus
    source: str
    affected_asset: Optional[str]
    created_at: datetime
    resolved_at: Optional[datetime]


# --- Vulnerabilities ---

class VulnerabilityReportCreate(BaseModel):
    agent_id: Optional[str] = None
    target_type: str
    target_name: str
    vulnerability_details: Dict[str, Any] = {}
    remediation_steps: Optional[str] = None
    risk_score: int = 0


class VulnerabilityReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    agent_id: Optional[str]
    target_type: str
    target_name: str
    vulnerability_details: Dict[str, Any]
    remediation_steps: Optional[str]
    risk_score: int
    created_at: datetime


# --- Security Policies ---

class SecurityPolicyCreate(BaseModel):
    name: str
    rule_type: str
    config_json: Dict[str, Any] = {}


class SecurityPolicyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    rule_type: str
    config_json: Dict[str, Any]
    is_active: bool
    created_at: datetime


# --- Security Scopes ---

class SecurityScopeCreate(BaseModel):
    name: str
    description: Optional[str] = None


class SecurityScopeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: Optional[str]
    is_active: bool
    created_at: datetime


# --- Authorized Targets ---

class AuthorizedTargetCreate(BaseModel):
    target_type: str
    target_value: str
    notes: Optional[str] = None


class AuthorizedTargetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    scope_id: str
    target_type: str
    target_value: str
    notes: Optional[str]
    is_active: bool
    created_at: datetime


# --- Red Team Runs ---

class RedTeamRunCreate(BaseModel):
    scope_id: str
    name: str
    scanner_config_id: Optional[str] = None


class RedTeamRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    scope_id: str
    scanner_config_id: Optional[str]
    name: str
    status: RunStatus
    findings_count: int
    started_at: Optional[datetime]
    finished_at: Optional[datetime]
    created_at: datetime


# --- Security Findings ---

class SecurityFindingCreate(BaseModel):
    red_team_run_id: Optional[str] = None
    blue_team_run_id: Optional[str] = None
    severity: FindingSeverity = FindingSeverity.medium
    title: str
    description: Optional[str] = None
    affected_target: Optional[str] = None
    cve_id: Optional[str] = None
    cwe_id: Optional[str] = None
    source: Optional[str] = None


class SecurityFindingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    red_team_run_id: Optional[str]
    blue_team_run_id: Optional[str]
    severity: FindingSeverity
    title: str
    description: Optional[str]
    affected_target: Optional[str]
    cve_id: Optional[str]
    cwe_id: Optional[str]
    source: Optional[str]
    auto_incident_created: bool
    incident_id: Optional[str]
    created_at: datetime


# --- Blue Team Runs ---

class BlueTeamRunCreate(BaseModel):
    name: str


class BlueTeamRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    status: RunStatus
    findings_analyzed: int
    started_at: Optional[datetime]
    finished_at: Optional[datetime]
    created_at: datetime


# --- Mitigation Tasks ---

class MitigationTaskCreate(BaseModel):
    title: str
    description: Optional[str] = None
    assignee_agent_id: Optional[str] = None


class MitigationTaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    finding_id: str
    title: str
    description: Optional[str]
    assignee_agent_id: Optional[str]
    status: MitigationStatus
    created_at: datetime
    resolved_at: Optional[datetime]


# --- Risk Reports ---

class RiskReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    total_findings: int
    critical_count: int
    high_count: int
    medium_count: int
    low_count: int
    risk_score: int
    recommendations: List[str]
    generated_at: datetime
    created_at: datetime
