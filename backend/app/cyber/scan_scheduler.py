import asyncio
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.cyber.models import (
    AuthorizedTarget, CyberIncident, FindingSeverity, IncidentSeverity,
    MitigationStatus, MitigationTask, RedTeamRun, RunStatus, ScanJob,
    ScanJobStatus, ScannerConfig as ScannerConfigModel, SecurityFinding,
    SecurityScope,
)
from app.cyber.scanner import ScannerConfig, SecurityAlert, get_scanner_instance
from app.security import decrypt_secret


class AlertNormalizer:
    RISK_MAP = {
        "High": FindingSeverity.high,
        "Medium": FindingSeverity.medium,
        "Low": FindingSeverity.low,
        "Informational": FindingSeverity.info,
        "Critical": FindingSeverity.critical,
    }

    @classmethod
    def normalize_risk(cls, risk: str) -> FindingSeverity:
        return cls.RISK_MAP.get(risk, FindingSeverity.medium)

    @classmethod
    def normalize_confidence(cls, confidence: str) -> Optional[str]:
        if not confidence:
            return None
        return confidence


async def process_alerts_for_ticketing(
    db: Session,
    alerts: list[SecurityAlert],
    red_team_run: RedTeamRun,
) -> list[SecurityFinding]:
    findings = []
    for alert in alerts:
        severity = AlertNormalizer.normalize_risk(alert.risk)

        finding = SecurityFinding(
            red_team_run_id=red_team_run.id,
            severity=severity,
            title=alert.name,
            description=alert.description or "",
            affected_target=alert.url or "",
            cwe_id=alert.cwe or None,
            source=alert.source or "manual",
        )
        db.add(finding)
        db.flush()

        if severity in (FindingSeverity.critical, FindingSeverity.high):
            incident_severity = (
                IncidentSeverity.critical
                if severity == FindingSeverity.critical
                else IncidentSeverity.high
            )
            incident = CyberIncident(
                title=f"[AUTO-SCAN] {severity.value.upper()}: {alert.name}",
                description=alert.description or "",
                severity=incident_severity,
                source=f"Scanner: {alert.source}",
                affected_asset=alert.url or "",
            )
            db.add(incident)
            db.flush()
            finding.auto_incident_created = True
            finding.incident_id = incident.id

        mitigation = MitigationTask(
            finding_id=finding.id,
            title=f"Remediate: {alert.name}",
            description=alert.solution or alert.description or "",
            status=MitigationStatus.open,
        )
        db.add(mitigation)

        findings.append(finding)

    red_team_run.findings_count = len(findings)
    db.flush()
    return findings


async def run_scheduled_scan(
    db: Session,
    scanner_config_id: str,
    target_url: str,
    scope_id: Optional[str] = None,
) -> RedTeamRun:
    scanner_config = db.query(ScannerConfigModel).filter(
        ScannerConfigModel.id == scanner_config_id
    ).first()
    if not scanner_config:
        raise ValueError(f"Scanner config {scanner_config_id} not found")

    if scope_id is None:
        target = db.query(AuthorizedTarget).filter(
            AuthorizedTarget.target_value == target_url,
            AuthorizedTarget.is_active == True,  # noqa: E712
        ).first()
        if not target:
            scope = SecurityScope(name=f"Auto-scope: {target_url}")
            db.add(scope)
            db.flush()
            target = AuthorizedTarget(
                scope_id=scope.id,
                target_type="url",
                target_value=target_url,
            )
            db.add(target)
            db.flush()
        scope_id = target.scope_id

    red_team_run = RedTeamRun(
        scope_id=scope_id,
        name=f"Scan: {scanner_config.name} -> {target_url}",
        scanner_config_id=scanner_config_id,
        status=RunStatus.running,
        started_at=datetime.utcnow(),
    )
    db.add(red_team_run)
    db.flush()

    pydantic_config = ScannerConfig(
        id=scanner_config.id,
        name=scanner_config.name,
        scanner_type=scanner_config.scanner_type.value,
        base_url=scanner_config.base_url,
        api_key=decrypt_secret(scanner_config.api_key),
        is_active=scanner_config.is_active,
    )

    scanner = get_scanner_instance(scanner_config.scanner_type.value, pydantic_config)

    try:
        spider_id = await scanner.start_spider(target_url)
        while True:
            status = await scanner.spider_status(spider_id)
            if status >= 100:
                break
            await asyncio.sleep(2)

        active_id = await scanner.active_scan(target_url)
        while True:
            status = await scanner.active_scan_status(active_id)
            if status >= 100:
                break
            await asyncio.sleep(2)

        raw_alerts = await scanner.get_alerts(target_url)
        await process_alerts_for_ticketing(db, raw_alerts, red_team_run)

        red_team_run.status = RunStatus.completed
        red_team_run.finished_at = datetime.utcnow()
    except Exception:
        red_team_run.status = RunStatus.failed
        red_team_run.finished_at = datetime.utcnow()
    finally:
        await scanner.close()

    db.flush()
    return red_team_run
