import asyncio
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.cyber.models import (
    AuthorizedTarget, BlueTeamRun, CyberIncident, FindingSeverity,
    IncidentSeverity, IncidentStatus, MitigationStatus, MitigationTask,
    RedTeamRun, RiskReport, RunStatus, ScanJob, ScanJobStatus,
    ScannerConfig, ScannerType, SecurityFinding, SecurityPolicy,
    SecurityScope, VulnerabilityReport,
)
from app.cyber.schemas import (
    AuthorizedTargetCreate, AuthorizedTargetResponse,
    BlueTeamRunCreate, BlueTeamRunResponse,
    CyberIncidentCreate, CyberIncidentResponse,
    MitigationTaskCreate, MitigationTaskResponse,
    RedTeamRunCreate, RedTeamRunResponse,
    RiskReportResponse,
    ScanJobCreate, ScanJobResponse,
    ScannerConfigCreate, ScannerConfigResponse,
    SecurityAlert,
    SecurityFindingCreate, SecurityFindingResponse,
    SecurityPolicyCreate, SecurityPolicyResponse,
    SecurityScopeCreate, SecurityScopeResponse,
    VulnerabilityReportCreate, VulnerabilityReportResponse,
)
from app.cyber.scan_scheduler import process_alerts_for_ticketing
from app.cyber.scanner import get_scanner_instance as get_scanner
from app.cyber.scanner import ScannerConfig as ScannerPydanticConfig
from app.security import decrypt_secret, encrypt_secret

router = APIRouter(prefix="/api/cyber", tags=["cyber"])


# --- Incidents ---

@router.get("/incidents", response_model=list[CyberIncidentResponse])
def list_incidents(status: Optional[IncidentStatus] = None, db: Session = Depends(get_db)):
    q = db.query(CyberIncident)
    if status:
        q = q.filter(CyberIncident.status == status)
    return q.order_by(CyberIncident.created_at.desc()).all()


@router.post("/incidents", response_model=CyberIncidentResponse, status_code=201)
def create_incident(data: CyberIncidentCreate, db: Session = Depends(get_db)):
    incident = CyberIncident(**data.model_dump())
    db.add(incident)
    db.commit()
    db.refresh(incident)
    return incident


@router.patch("/incidents/{incident_id}/status", response_model=CyberIncidentResponse)
def update_incident_status(incident_id: str, status: IncidentStatus, db: Session = Depends(get_db)):
    incident = db.query(CyberIncident).filter(CyberIncident.id == incident_id).first()
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")
    incident.status = status
    if status in [IncidentStatus.resolved, IncidentStatus.mitigated, IncidentStatus.false_positive]:
        incident.resolved_at = datetime.utcnow()
    db.commit()
    db.refresh(incident)
    return incident


# --- Vulnerabilities ---

@router.get("/vulnerabilities", response_model=list[VulnerabilityReportResponse])
def list_vulnerabilities(db: Session = Depends(get_db)):
    return db.query(VulnerabilityReport).order_by(VulnerabilityReport.risk_score.desc()).all()


@router.post("/vulnerabilities", response_model=VulnerabilityReportResponse, status_code=201)
def create_vulnerability(data: VulnerabilityReportCreate, db: Session = Depends(get_db)):
    vuln = VulnerabilityReport(**data.model_dump())
    db.add(vuln)
    db.commit()
    db.refresh(vuln)
    return vuln


# --- Security Policies ---

@router.get("/policies", response_model=list[SecurityPolicyResponse])
def list_policies(db: Session = Depends(get_db)):
    return db.query(SecurityPolicy).all()


@router.post("/policies", response_model=SecurityPolicyResponse, status_code=201)
def create_policy(data: SecurityPolicyCreate, db: Session = Depends(get_db)):
    policy = SecurityPolicy(**data.model_dump())
    db.add(policy)
    db.commit()
    db.refresh(policy)
    return policy


@router.patch("/policies/{policy_id}/toggle", response_model=SecurityPolicyResponse)
def toggle_policy(policy_id: str, db: Session = Depends(get_db)):
    policy = db.query(SecurityPolicy).filter(SecurityPolicy.id == policy_id).first()
    if not policy:
        raise HTTPException(status_code=404, detail="Policy not found")
    policy.is_active = not policy.is_active
    db.commit()
    db.refresh(policy)
    return policy


# --- Security Scopes ---

@router.get("/scopes", response_model=list[SecurityScopeResponse])
def list_scopes(db: Session = Depends(get_db)):
    return db.query(SecurityScope).order_by(SecurityScope.created_at.desc()).all()


@router.post("/scopes", response_model=SecurityScopeResponse, status_code=201)
def create_scope(data: SecurityScopeCreate, db: Session = Depends(get_db)):
    scope = SecurityScope(**data.model_dump())
    db.add(scope)
    db.commit()
    db.refresh(scope)
    return scope


@router.get("/scopes/{scope_id}", response_model=SecurityScopeResponse)
def get_scope(scope_id: str, db: Session = Depends(get_db)):
    scope = db.query(SecurityScope).filter(SecurityScope.id == scope_id).first()
    if not scope:
        raise HTTPException(status_code=404, detail="Scope not found")
    return scope


# --- Authorized Targets ---

@router.get("/scopes/{scope_id}/targets", response_model=list[AuthorizedTargetResponse])
def list_targets(scope_id: str, db: Session = Depends(get_db)):
    scope = db.query(SecurityScope).filter(SecurityScope.id == scope_id).first()
    if not scope:
        raise HTTPException(status_code=404, detail="Scope not found")
    return db.query(AuthorizedTarget).filter(AuthorizedTarget.scope_id == scope_id).all()


@router.post("/scopes/{scope_id}/targets", response_model=AuthorizedTargetResponse, status_code=201)
def add_target(scope_id: str, data: AuthorizedTargetCreate, db: Session = Depends(get_db)):
    scope = db.query(SecurityScope).filter(SecurityScope.id == scope_id).first()
    if not scope:
        raise HTTPException(status_code=404, detail="Scope not found")
    target = AuthorizedTarget(scope_id=scope_id, **data.model_dump())
    db.add(target)
    db.commit()
    db.refresh(target)
    return target


# --- Red Team Runs ---

@router.get("/red-team-runs", response_model=list[RedTeamRunResponse])
def list_red_team_runs(db: Session = Depends(get_db)):
    return db.query(RedTeamRun).order_by(RedTeamRun.created_at.desc()).all()


@router.post("/red-team-runs", response_model=RedTeamRunResponse, status_code=201)
def create_red_team_run(data: RedTeamRunCreate, db: Session = Depends(get_db)):
    scope = db.query(SecurityScope).filter(SecurityScope.id == data.scope_id).first()
    if not scope:
        raise HTTPException(status_code=404, detail="Scope not found — Red Team requires an authorized scope")
    run = RedTeamRun(**data.model_dump())
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


@router.post("/red-team-runs/{run_id}/start", response_model=RedTeamRunResponse)
def start_red_team_run(run_id: str, db: Session = Depends(get_db)):
    run = db.query(RedTeamRun).filter(RedTeamRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    run.status = RunStatus.running
    run.started_at = datetime.utcnow()
    db.commit()
    db.refresh(run)
    return run


@router.post("/red-team-runs/{run_id}/complete", response_model=RedTeamRunResponse)
def complete_red_team_run(run_id: str, db: Session = Depends(get_db)):
    run = db.query(RedTeamRun).filter(RedTeamRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    run.status = RunStatus.completed
    run.finished_at = datetime.utcnow()
    run.findings_count = db.query(SecurityFinding).filter(SecurityFinding.red_team_run_id == run_id).count()
    db.commit()
    db.refresh(run)
    return run


# --- Security Findings ---

@router.get("/findings", response_model=list[SecurityFindingResponse])
def list_findings(severity: Optional[FindingSeverity] = None, db: Session = Depends(get_db)):
    q = db.query(SecurityFinding)
    if severity:
        q = q.filter(SecurityFinding.severity == severity)
    return q.order_by(SecurityFinding.created_at.desc()).all()


@router.post("/red-team-runs/{run_id}/findings", response_model=SecurityFindingResponse, status_code=201)
def add_finding(run_id: str, data: SecurityFindingCreate, db: Session = Depends(get_db)):
    run = db.query(RedTeamRun).filter(RedTeamRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    finding = SecurityFinding(
        red_team_run_id=run_id,
        **data.model_dump(exclude={"red_team_run_id", "blue_team_run_id"}),
    )

    # Critical findings auto-create an incident
    if finding.severity == FindingSeverity.critical:
        incident = CyberIncident(
            title=f"[AUTO] Critical Finding: {finding.title}",
            description=finding.description,
            severity=IncidentSeverity.critical,
            source="Red Team Auto",
            affected_asset=finding.affected_target,
        )
        db.add(incident)
        db.flush()
        finding.auto_incident_created = True
        finding.incident_id = incident.id

    db.add(finding)
    db.commit()
    db.refresh(finding)
    return finding


# --- Blue Team Runs ---

@router.get("/blue-team-runs", response_model=list[BlueTeamRunResponse])
def list_blue_team_runs(db: Session = Depends(get_db)):
    return db.query(BlueTeamRun).order_by(BlueTeamRun.created_at.desc()).all()


@router.post("/blue-team-runs", response_model=BlueTeamRunResponse, status_code=201)
def create_blue_team_run(data: BlueTeamRunCreate, db: Session = Depends(get_db)):
    run = BlueTeamRun(**data.model_dump())
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


@router.post("/blue-team-runs/{run_id}/analyze/{finding_id}", response_model=SecurityFindingResponse)
def blue_team_analyze_finding(run_id: str, finding_id: str, db: Session = Depends(get_db)):
    run = db.query(BlueTeamRun).filter(BlueTeamRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Blue team run not found")
    finding = db.query(SecurityFinding).filter(SecurityFinding.id == finding_id).first()
    if not finding:
        raise HTTPException(status_code=404, detail="Finding not found")
    finding.blue_team_run_id = run_id
    run.findings_analyzed += 1
    db.commit()
    db.refresh(finding)
    return finding


# --- Mitigation Tasks ---

@router.get("/findings/{finding_id}/mitigations", response_model=list[MitigationTaskResponse])
def list_mitigations(finding_id: str, db: Session = Depends(get_db)):
    finding = db.query(SecurityFinding).filter(SecurityFinding.id == finding_id).first()
    if not finding:
        raise HTTPException(status_code=404, detail="Finding not found")
    return db.query(MitigationTask).filter(MitigationTask.finding_id == finding_id).all()


@router.post("/findings/{finding_id}/mitigations", response_model=MitigationTaskResponse, status_code=201)
def create_mitigation(finding_id: str, data: MitigationTaskCreate, db: Session = Depends(get_db)):
    finding = db.query(SecurityFinding).filter(SecurityFinding.id == finding_id).first()
    if not finding:
        raise HTTPException(status_code=404, detail="Finding not found")
    task = MitigationTask(finding_id=finding_id, **data.model_dump())
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@router.patch("/mitigations/{task_id}/resolve", response_model=MitigationTaskResponse)
def resolve_mitigation(task_id: str, db: Session = Depends(get_db)):
    task = db.query(MitigationTask).filter(MitigationTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Mitigation task not found")
    task.status = MitigationStatus.resolved
    task.resolved_at = datetime.utcnow()
    db.commit()
    db.refresh(task)
    return task


# --- Scanner Configs ---

@router.get("/scanners", response_model=list[ScannerConfigResponse])
def list_scanners(db: Session = Depends(get_db)):
    return db.query(ScannerConfig).order_by(ScannerConfig.created_at.desc()).all()


@router.post("/scanners", response_model=ScannerConfigResponse, status_code=201)
def create_scanner(data: ScannerConfigCreate, db: Session = Depends(get_db)):
    encrypted_key = encrypt_secret(data.api_key) if data.api_key else None
    scanner = ScannerConfig(
        name=data.name,
        scanner_type=data.scanner_type,
        base_url=data.base_url,
        api_key=encrypted_key,
        is_active=data.is_active,
    )
    db.add(scanner)
    db.commit()
    db.refresh(scanner)
    return scanner


@router.get("/scanners/{scanner_id}", response_model=ScannerConfigResponse)
def get_scanner_config(scanner_id: str, db: Session = Depends(get_db)):
    scanner = db.query(ScannerConfig).filter(ScannerConfig.id == scanner_id).first()
    if not scanner:
        raise HTTPException(status_code=404, detail="Scanner config not found")
    return scanner


@router.delete("/scanners/{scanner_id}", status_code=204)
def delete_scanner(scanner_id: str, db: Session = Depends(get_db)):
    scanner = db.query(ScannerConfig).filter(ScannerConfig.id == scanner_id).first()
    if not scanner:
        raise HTTPException(status_code=404, detail="Scanner config not found")
    db.delete(scanner)
    db.commit()
    return None


@router.post("/scanners/{scanner_id}/test")
async def test_scanner_connection(scanner_id: str, db: Session = Depends(get_db)):
    scanner_config = db.query(ScannerConfig).filter(ScannerConfig.id == scanner_id).first()
    if not scanner_config:
        raise HTTPException(status_code=404, detail="Scanner config not found")

    pydantic_config = ScannerPydanticConfig(
        id=scanner_config.id,
        name=scanner_config.name,
        scanner_type=scanner_config.scanner_type.value,
        base_url=scanner_config.base_url,
        api_key=decrypt_secret(scanner_config.api_key),
        is_active=scanner_config.is_active,
    )

    try:
        scanner = get_scanner(scanner_config.scanner_type.value, pydantic_config)
        ok = await scanner.test_connection()
        await scanner.close()
        return {"ok": ok, "scanner_id": scanner_id}
    except Exception as e:
        return {"ok": False, "scanner_id": scanner_id, "error": str(e)}


@router.post("/scanners/{scanner_id}/scan", response_model=ScanJobResponse, status_code=201)
async def start_scan(
    scanner_id: str,
    data: ScanJobCreate,
    db: Session = Depends(get_db),
):
    scanner_config = db.query(ScannerConfig).filter(ScannerConfig.id == scanner_id).first()
    if not scanner_config:
        raise HTTPException(status_code=404, detail="Scanner config not found")
    if not scanner_config.is_active:
        raise HTTPException(status_code=400, detail="Scanner is not active")

    target = db.query(AuthorizedTarget).filter(
        AuthorizedTarget.target_value == data.target_url,
        AuthorizedTarget.is_active == True,  # noqa: E712
    ).first()
    if not target:
        raise HTTPException(status_code=400, detail="Target URL not in any authorized scope — add it first")

    scan_job = ScanJob(
        scanner_config_id=scanner_id,
        target_id=target.id,
        status=ScanJobStatus.pending,
    )
    db.add(scan_job)
    db.commit()
    db.refresh(scan_job)

    scan_job.status = ScanJobStatus.running
    scan_job.started_at = datetime.utcnow()
    db.commit()

    red_team_run = RedTeamRun(
        scope_id=target.scope_id,
        name=f"Auto Scan: {scanner_config.name} -> {data.target_url}",
        scanner_config_id=scanner_id,
        status=RunStatus.running,
        started_at=datetime.utcnow(),
    )
    db.add(red_team_run)
    db.commit()
    db.refresh(red_team_run)

    try:
        pydantic_config = ScannerPydanticConfig(
            id=scanner_config.id,
            name=scanner_config.name,
            scanner_type=scanner_config.scanner_type.value,
            base_url=scanner_config.base_url,
            api_key=decrypt_secret(scanner_config.api_key),
            is_active=scanner_config.is_active,
        )

        scanner = get_scanner(scanner_config.scanner_type.value, pydantic_config)

        spider_id = await scanner.start_spider(data.target_url)
        while True:
            status = await scanner.spider_status(spider_id)
            if status >= 100:
                break
            await asyncio.sleep(2)

        active_id = await scanner.active_scan(data.target_url)
        while True:
            status = await scanner.active_scan_status(active_id)
            if status >= 100:
                break
            await asyncio.sleep(2)

        raw_alerts = await scanner.get_alerts(data.target_url)
        findings = await process_alerts_for_ticketing(db, raw_alerts, red_team_run)
        await scanner.close()

        red_team_run.status = RunStatus.completed
        red_team_run.finished_at = datetime.utcnow()
        red_team_run.findings_count = len(findings)

        scan_job.status = ScanJobStatus.completed
        scan_job.finished_at = datetime.utcnow()
        scan_job.findings_count = len(findings)
        db.commit()
        db.refresh(scan_job)
    except Exception as e:
        red_team_run.status = RunStatus.failed
        red_team_run.finished_at = datetime.utcnow()
        scan_job.status = ScanJobStatus.failed
        scan_job.finished_at = datetime.utcnow()
        db.commit()
        raise HTTPException(status_code=500, detail=f"Scan failed: {str(e)}")

    return scan_job


# --- Scan Jobs ---

@router.get("/scans", response_model=list[ScanJobResponse])
def list_scan_jobs(db: Session = Depends(get_db)):
    return db.query(ScanJob).order_by(ScanJob.created_at.desc()).all()


@router.get("/scans/{scan_id}", response_model=ScanJobResponse)
def get_scan_job(scan_id: str, db: Session = Depends(get_db)):
    scan_job = db.query(ScanJob).filter(ScanJob.id == scan_id).first()
    if not scan_job:
        raise HTTPException(status_code=404, detail="Scan job not found")
    return scan_job


# --- Alerts Import / List ---

@router.post("/alerts/import", response_model=list[SecurityFindingResponse], status_code=201)
def import_alerts(
    alerts: list[SecurityAlert],
    target_url: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    if not alerts:
        raise HTTPException(status_code=400, detail="No alerts provided")

    scope = db.query(SecurityScope).first()
    if not scope:
        scope = SecurityScope(name="Imported Alerts Scope")
        db.add(scope)
        db.flush()

    target_val = target_url or (alerts[0].url or "unknown")
    target = db.query(AuthorizedTarget).filter(
        AuthorizedTarget.target_value == target_val,
    ).first()
    if not target:
        target = AuthorizedTarget(
            scope_id=scope.id,
            target_type="url",
            target_value=target_val,
        )
        db.add(target)
        db.flush()

    red_team_run = RedTeamRun(
        scope_id=scope.id,
        name=f"Manual Alert Import: {target_val}",
        status=RunStatus.completed,
        started_at=datetime.utcnow(),
        finished_at=datetime.utcnow(),
    )
    db.add(red_team_run)
    db.flush()

    findings = asyncio.run(process_alerts_for_ticketing(db, alerts, red_team_run))
    db.commit()
    for f in findings:
        db.refresh(f)
    return findings


@router.get("/alerts", response_model=list[SecurityFindingResponse])
def list_alerts(severity: Optional[FindingSeverity] = None, db: Session = Depends(get_db)):
    q = db.query(SecurityFinding).filter(SecurityFinding.source != None)  # noqa: E711
    if severity:
        q = q.filter(SecurityFinding.severity == severity)
    return q.order_by(SecurityFinding.created_at.desc()).all()


# --- Risk Reports ---

@router.get("/risk-reports", response_model=list[RiskReportResponse])
def list_risk_reports(db: Session = Depends(get_db)):
    return db.query(RiskReport).order_by(RiskReport.generated_at.desc()).all()


@router.post("/risk-reports/generate", response_model=RiskReportResponse, status_code=201)
def generate_risk_report(db: Session = Depends(get_db)):
    findings = db.query(SecurityFinding).all()
    counts = {sev: 0 for sev in FindingSeverity}
    for f in findings:
        counts[f.severity] += 1

    total = len(findings)
    # Weighted risk score: critical=40, high=20, medium=10, low=5, info=1 (capped at 100)
    score = min(100, counts[FindingSeverity.critical] * 40 + counts[FindingSeverity.high] * 20
                + counts[FindingSeverity.medium] * 10 + counts[FindingSeverity.low] * 5
                + counts[FindingSeverity.info])

    recs = []
    if counts[FindingSeverity.critical] > 0:
        recs.append(f"Address {counts[FindingSeverity.critical]} critical finding(s) immediately")
    if counts[FindingSeverity.high] > 0:
        recs.append(f"Remediate {counts[FindingSeverity.high]} high-severity finding(s) within 24h")

    report = RiskReport(
        total_findings=total,
        critical_count=counts[FindingSeverity.critical],
        high_count=counts[FindingSeverity.high],
        medium_count=counts[FindingSeverity.medium],
        low_count=counts[FindingSeverity.low],
        risk_score=score,
        recommendations=recs,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report
