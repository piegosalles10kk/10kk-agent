import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, get_db
from app.cyber.models import IncidentSeverity, IncidentStatus

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_cyber.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


client = TestClient(app)


# --- helpers ---

def make_scope(name="Prod Scope"):
    return client.post("/api/cyber/scopes", json={"name": name, "description": "Test scope"}).json()


def make_run(scope_id, name="Red Run 1"):
    return client.post("/api/cyber/red-team-runs", json={"scope_id": scope_id, "name": name}).json()


def make_finding(run_id, severity="medium", title="XSS Found"):
    return client.post(
        f"/api/cyber/red-team-runs/{run_id}/findings",
        json={"severity": severity, "title": title, "description": "Details"},
    ).json()


# --- Incidents ---

def test_create_incident():
    response = client.post(
        "/api/cyber/incidents",
        json={"title": "SQL Injection Attempt", "description": "Detected pattern", "severity": "high", "source": "Agent Audit"},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "SQL Injection Attempt"
    assert data["severity"] == "high"


def test_list_incidents():
    client.post("/api/cyber/incidents", json={"title": "I1", "source": "S1"})
    response = client.get("/api/cyber/incidents")
    assert response.status_code == 200
    assert len(response.json()) == 1


def test_update_incident_status():
    resp = client.post("/api/cyber/incidents", json={"title": "I2", "source": "S2"})
    incident_id = resp.json()["id"]
    response = client.patch(f"/api/cyber/incidents/{incident_id}/status", params={"status": "resolved"})
    assert response.status_code == 200
    assert response.json()["status"] == "resolved"
    assert response.json()["resolved_at"] is not None


def test_update_incident_not_found():
    resp = client.patch("/api/cyber/incidents/nonexistent/status", params={"status": "resolved"})
    assert resp.status_code == 404


# --- Vulnerabilities ---

def test_list_vulnerabilities():
    response = client.get("/api/cyber/vulnerabilities")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_create_vulnerability():
    resp = client.post(
        "/api/cyber/vulnerabilities",
        json={"target_type": "code", "target_name": "auth.py", "risk_score": 80},
    )
    assert resp.status_code == 201
    assert resp.json()["risk_score"] == 80


# --- Security Policies ---

def test_create_policy():
    resp = client.post("/api/cyber/policies", json={"name": "Block Tor", "rule_type": "blocklist"})
    assert resp.status_code == 201
    assert resp.json()["name"] == "Block Tor"


def test_toggle_policy():
    policy = client.post("/api/cyber/policies", json={"name": "P1", "rule_type": "allowlist"}).json()
    assert policy["is_active"] is True
    resp = client.patch(f"/api/cyber/policies/{policy['id']}/toggle")
    assert resp.status_code == 200
    assert resp.json()["is_active"] is False


# --- Security Scopes ---

def test_create_scope():
    resp = client.post("/api/cyber/scopes", json={"name": "Production", "description": "Prod env"})
    assert resp.status_code == 201
    assert resp.json()["name"] == "Production"
    assert resp.json()["is_active"] is True


def test_list_scopes():
    make_scope("S1")
    make_scope("S2")
    resp = client.get("/api/cyber/scopes")
    assert resp.status_code == 200
    assert len(resp.json()) == 2


def test_get_scope_not_found():
    resp = client.get("/api/cyber/scopes/nonexistent")
    assert resp.status_code == 404


# --- Authorized Targets ---

def test_add_target_to_scope():
    scope = make_scope()
    resp = client.post(
        f"/api/cyber/scopes/{scope['id']}/targets",
        json={"target_type": "host", "target_value": "192.168.1.1", "notes": "Main server"},
    )
    assert resp.status_code == 201
    assert resp.json()["target_value"] == "192.168.1.1"
    assert resp.json()["scope_id"] == scope["id"]


def test_list_targets():
    scope = make_scope()
    client.post(f"/api/cyber/scopes/{scope['id']}/targets", json={"target_type": "url", "target_value": "https://a.com"})
    client.post(f"/api/cyber/scopes/{scope['id']}/targets", json={"target_type": "host", "target_value": "10.0.0.1"})
    resp = client.get(f"/api/cyber/scopes/{scope['id']}/targets")
    assert resp.status_code == 200
    assert len(resp.json()) == 2


def test_add_target_scope_not_found():
    resp = client.post("/api/cyber/scopes/bad/targets", json={"target_type": "host", "target_value": "x"})
    assert resp.status_code == 404


# --- Red Team Runs ---

def test_create_red_team_run():
    scope = make_scope()
    resp = client.post("/api/cyber/red-team-runs", json={"scope_id": scope["id"], "name": "Pentest Q1"})
    assert resp.status_code == 201
    assert resp.json()["status"] == "pending"
    assert resp.json()["scope_id"] == scope["id"]


def test_red_team_run_requires_scope():
    resp = client.post("/api/cyber/red-team-runs", json={"scope_id": "nonexistent", "name": "Bad Run"})
    assert resp.status_code == 404


def test_start_red_team_run():
    scope = make_scope()
    run = make_run(scope["id"])
    resp = client.post(f"/api/cyber/red-team-runs/{run['id']}/start")
    assert resp.status_code == 200
    assert resp.json()["status"] == "running"
    assert resp.json()["started_at"] is not None


def test_complete_red_team_run():
    scope = make_scope()
    run = make_run(scope["id"])
    client.post(f"/api/cyber/red-team-runs/{run['id']}/start")
    make_finding(run["id"])
    make_finding(run["id"], severity="high", title="CSRF")
    resp = client.post(f"/api/cyber/red-team-runs/{run['id']}/complete")
    assert resp.status_code == 200
    assert resp.json()["status"] == "completed"
    assert resp.json()["findings_count"] == 2


# --- Security Findings ---

def test_add_finding_to_run():
    scope = make_scope()
    run = make_run(scope["id"])
    resp = client.post(
        f"/api/cyber/red-team-runs/{run['id']}/findings",
        json={"severity": "high", "title": "Open Port 22", "affected_target": "10.0.0.5"},
    )
    assert resp.status_code == 201
    assert resp.json()["severity"] == "high"
    assert resp.json()["red_team_run_id"] == run["id"]


def test_critical_finding_auto_creates_incident():
    scope = make_scope()
    run = make_run(scope["id"])
    resp = client.post(
        f"/api/cyber/red-team-runs/{run['id']}/findings",
        json={"severity": "critical", "title": "RCE Vulnerability", "affected_target": "api.prod"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["auto_incident_created"] is True
    assert data["incident_id"] is not None

    # Verify the incident was actually created
    incidents = client.get("/api/cyber/incidents").json()
    assert any(i["severity"] == "critical" for i in incidents)


def test_list_findings_filter_by_severity():
    scope = make_scope()
    run = make_run(scope["id"])
    make_finding(run["id"], severity="low", title="Info Leak")
    make_finding(run["id"], severity="high", title="SQL Injection")
    resp = client.get("/api/cyber/findings?severity=high")
    assert resp.status_code == 200
    assert all(f["severity"] == "high" for f in resp.json())


# --- Blue Team Runs ---

def test_create_blue_team_run():
    resp = client.post("/api/cyber/blue-team-runs", json={"name": "Blue Ops Q1"})
    assert resp.status_code == 201
    assert resp.json()["name"] == "Blue Ops Q1"
    assert resp.json()["status"] == "pending"


def test_blue_team_analyze_finding():
    scope = make_scope()
    run = make_run(scope["id"])
    finding = make_finding(run["id"])
    blue_run = client.post("/api/cyber/blue-team-runs", json={"name": "Blue Run"}).json()

    resp = client.post(f"/api/cyber/blue-team-runs/{blue_run['id']}/analyze/{finding['id']}")
    assert resp.status_code == 200
    assert resp.json()["blue_team_run_id"] == blue_run["id"]

    # findings_analyzed counter incremented
    updated_run = client.get("/api/cyber/blue-team-runs").json()[0]
    assert updated_run["findings_analyzed"] == 1


# --- Mitigation Tasks ---

def test_create_mitigation():
    scope = make_scope()
    run = make_run(scope["id"])
    finding = make_finding(run["id"])
    resp = client.post(
        f"/api/cyber/findings/{finding['id']}/mitigations",
        json={"title": "Patch the endpoint", "description": "Apply patch v1.2"},
    )
    assert resp.status_code == 201
    assert resp.json()["status"] == "open"
    assert resp.json()["finding_id"] == finding["id"]


def test_resolve_mitigation():
    scope = make_scope()
    run = make_run(scope["id"])
    finding = make_finding(run["id"])
    task = client.post(
        f"/api/cyber/findings/{finding['id']}/mitigations",
        json={"title": "Fix XSS"},
    ).json()
    resp = client.patch(f"/api/cyber/mitigations/{task['id']}/resolve")
    assert resp.status_code == 200
    assert resp.json()["status"] == "resolved"
    assert resp.json()["resolved_at"] is not None


def test_list_mitigations():
    scope = make_scope()
    run = make_run(scope["id"])
    finding = make_finding(run["id"])
    client.post(f"/api/cyber/findings/{finding['id']}/mitigations", json={"title": "M1"})
    client.post(f"/api/cyber/findings/{finding['id']}/mitigations", json={"title": "M2"})
    resp = client.get(f"/api/cyber/findings/{finding['id']}/mitigations")
    assert resp.status_code == 200
    assert len(resp.json()) == 2


# --- Risk Reports ---

def test_generate_risk_report_empty():
    resp = client.post("/api/cyber/risk-reports/generate")
    assert resp.status_code == 201
    data = resp.json()
    assert data["total_findings"] == 0
    assert data["risk_score"] == 0


def test_generate_risk_report_with_findings():
    scope = make_scope()
    run = make_run(scope["id"])
    make_finding(run["id"], severity="critical", title="RCE")
    make_finding(run["id"], severity="high", title="SSRF")
    make_finding(run["id"], severity="medium", title="XSS")

    resp = client.post("/api/cyber/risk-reports/generate")
    assert resp.status_code == 201
    data = resp.json()
    # critical=1(40) + high=1(20) + medium=1(10) = 70
    assert data["risk_score"] == 70
    assert data["critical_count"] == 1
    assert data["high_count"] == 1
    assert len(data["recommendations"]) >= 2


# --- Scanner Unit Tests (mocked httpx) ---

def test_zap_scanner_spider():
    post_resp = MagicMock()
    post_resp.raise_for_status.return_value = None
    post_resp.json.return_value = {"scan": "spider-scan-1"}
    get_resp = MagicMock()
    get_resp.raise_for_status.return_value = None
    get_resp.json.return_value = {"status": "100"}

    mock_client = AsyncMock()
    mock_client.post.return_value = post_resp
    mock_client.get.return_value = get_resp

    with patch("httpx.AsyncClient", return_value=mock_client):
        from app.cyber.scanner import ScannerConfig, ZAPScanner
        config = ScannerConfig(
            id="test-1", name="test-zap", scanner_type="zap",
            base_url="http://zap:8080", api_key="testkey", is_active=True,
        )
        scanner = ZAPScanner(config)

        async def _run():
            scan_id = await scanner.start_spider("http://target.com")
            assert scan_id == "spider-scan-1"
            status = await scanner.spider_status(scan_id)
            assert status == 100
            await scanner.close()

        asyncio.run(_run())


def test_zap_scanner_active_scan():
    post_resp = MagicMock()
    post_resp.raise_for_status.return_value = None
    post_resp.json.return_value = {"scan": "ascan-1"}
    get_resp = MagicMock()
    get_resp.raise_for_status.return_value = None
    get_resp.json.return_value = {"status": "100"}

    mock_client = AsyncMock()
    mock_client.post.return_value = post_resp
    mock_client.get.return_value = get_resp

    with patch("httpx.AsyncClient", return_value=mock_client):
        from app.cyber.scanner import ScannerConfig, ZAPScanner
        config = ScannerConfig(
            id="test-2", name="test-zap", scanner_type="zap",
            base_url="http://zap:8080", api_key="key", is_active=True,
        )
        scanner = ZAPScanner(config)

        async def _run():
            scan_id = await scanner.active_scan("http://target.com")
            assert scan_id == "ascan-1"
            status = await scanner.active_scan_status(scan_id)
            assert status == 100
            await scanner.close()

        asyncio.run(_run())


def test_zap_scanner_get_alerts():
    raw_zap_alerts = [
        {
            "alert": "XSS Vulnerability",
            "risk": "High",
            "confidence": "Medium",
            "description": "Cross-site scripting found",
            "url": "http://target.com/page?q=",
            "solution": "Sanitize input",
            "cweid": 79,
            "evidence": "<script>alert(1)</script>",
        },
        {
            "alert": "Info Leak",
            "risk": "Low",
            "confidence": "Low",
            "description": "Server header leaks version",
            "url": "http://target.com",
            "solution": "Remove header",
            "cweid": 200,
            "evidence": "Server: Apache/2.4.1",
        },
    ]
    get_resp = MagicMock()
    get_resp.raise_for_status.return_value = None
    get_resp.json.return_value = {"alerts": raw_zap_alerts}

    mock_client = AsyncMock()
    mock_client.get.return_value = get_resp
    mock_client.post.return_value = MagicMock()

    with patch("httpx.AsyncClient", return_value=mock_client):
        from app.cyber.scanner import ScannerConfig, ZAPScanner
        config = ScannerConfig(
            id="test-3", name="test-zap", scanner_type="zap",
            base_url="http://zap:8080", api_key="key", is_active=True,
        )
        scanner = ZAPScanner(config)

        async def _run():
            alerts = await scanner.get_alerts("http://target.com")
            assert len(alerts) == 2
            assert alerts[0].name == "XSS Vulnerability"
            assert alerts[0].risk == "High"
            assert alerts[0].source == "ZAP"
            assert alerts[0].cwe == "79"
            assert alerts[1].risk == "Low"
            await scanner.close()

        asyncio.run(_run())


# --- Alert Normalizer ---

def test_alert_normalizer():
    from app.cyber.scan_scheduler import AlertNormalizer
    from app.cyber.models import FindingSeverity

    assert AlertNormalizer.normalize_risk("High") == FindingSeverity.high
    assert AlertNormalizer.normalize_risk("Medium") == FindingSeverity.medium
    assert AlertNormalizer.normalize_risk("Low") == FindingSeverity.low
    assert AlertNormalizer.normalize_risk("Informational") == FindingSeverity.info
    assert AlertNormalizer.normalize_risk("Critical") == FindingSeverity.critical
    assert AlertNormalizer.normalize_risk("Unknown") == FindingSeverity.medium


# --- Scanner Config CRUD ---

def test_scanner_config_crud():
    resp = client.post("/api/cyber/scanners", json={
        "name": "ZAP Primary",
        "scanner_type": "zap",
        "base_url": "http://zap:8080",
        "api_key": "my-secret-key-123",
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "ZAP Primary"
    assert data["scanner_type"] == "zap"
    assert data["base_url"] == "http://zap:8080"
    assert data["is_active"] is True
    assert "api_key" not in data

    scanner_id = data["id"]
    get_resp = client.get(f"/api/cyber/scanners/{scanner_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["name"] == "ZAP Primary"

    list_resp = client.get("/api/cyber/scanners")
    assert len(list_resp.json()) == 1

    del_resp = client.delete(f"/api/cyber/scanners/{scanner_id}")
    assert del_resp.status_code == 204

    list_after = client.get("/api/cyber/scanners")
    assert len(list_after.json()) == 0


def test_scanner_config_not_found():
    resp = client.get("/api/cyber/scanners/nonexistent")
    assert resp.status_code == 404


# --- Scan Job Flow ---

def test_scan_job_flow():
    scanner = client.post("/api/cyber/scanners", json={
        "name": "ZAP Scan", "scanner_type": "zap",
        "base_url": "http://zap:8080", "api_key": "k",
    }).json()

    scope = make_scope("Scan Scope")
    target = client.post(
        f"/api/cyber/scopes/{scope['id']}/targets",
        json={"target_type": "url", "target_value": "http://target.com"},
    ).json()

    mock_scanner = AsyncMock()
    mock_scanner.start_spider.return_value = "spider-1"
    mock_scanner.spider_status.return_value = 100
    mock_scanner.active_scan.return_value = "ascan-1"
    mock_scanner.active_scan_status.return_value = 100
    mock_scanner.get_alerts.return_value = [
        type("Alert", (), {"name": "Test Alert", "risk": "Medium", "description": "Desc",
         "url": "http://target.com", "cwe": "79", "solution": "Fix", "source": "ZAP",
         "confidence": "Medium", "evidence": "ev"})()
    ]
    mock_scanner.close.return_value = None
    mock_scanner.test_connection.return_value = True

    with patch("app.cyber.routes.get_scanner", return_value=mock_scanner):
        resp = client.post(
            f"/api/cyber/scanners/{scanner['id']}/scan",
            json={"scanner_config_id": scanner["id"], "target_url": "http://target.com"},
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["status"] == "completed"
        assert data["findings_count"] == 1

    scans = client.get("/api/cyber/scans").json()
    assert len(scans) == 1

    single = client.get(f"/api/cyber/scans/{data['id']}")
    assert single.status_code == 200
    assert single.json()["status"] == "completed"


def test_scan_job_target_not_authorized():
    scanner = client.post("/api/cyber/scanners", json={
        "name": "ZAP", "scanner_type": "zap",
        "base_url": "http://zap:8080", "api_key": "k",
    }).json()

    resp = client.post(
        f"/api/cyber/scanners/{scanner['id']}/scan",
        json={"scanner_config_id": scanner["id"], "target_url": "http://unauthorized.com"},
    )
    assert resp.status_code == 400


# --- Alert Import & Auto Incident ---

def test_alert_to_finding_auto_incident():
    resp = client.post(
        "/api/cyber/alerts/import",
        json=[{
            "source": "ZAP",
            "name": "Critical RCE",
            "risk": "High",
            "description": "Remote code execution in /api",
            "url": "http://target.com/api",
            "cwe": "78",
        }],
    )
    assert resp.status_code == 201
    findings = resp.json()
    assert len(findings) == 1
    assert findings[0]["auto_incident_created"] is True
    assert findings[0]["incident_id"] is not None
    assert findings[0]["source"] == "ZAP"

    incidents = client.get("/api/cyber/incidents").json()
    assert any("Critical RCE" in i["title"] for i in incidents)


def test_import_alerts_empty():
    resp = client.post("/api/cyber/alerts/import", json=[])
    assert resp.status_code == 400


def test_list_alerts():
    client.post(
        "/api/cyber/alerts/import",
        json=[{"source": "ZAP", "name": "Alert A", "risk": "Medium",
               "url": "http://a.com", "description": "Desc A"}],
    )
    client.post(
        "/api/cyber/alerts/import",
        json=[{"source": "ZAP", "name": "Alert B", "risk": "High",
               "url": "http://b.com", "description": "Desc B"}],
    )
    resp = client.get("/api/cyber/alerts")
    assert resp.status_code == 200
    assert len(resp.json()) == 2

    resp_high = client.get("/api/cyber/alerts?severity=high")
    assert resp_high.status_code == 200
    assert all(f["severity"] == "high" for f in resp_high.json())


# --- Scanner Test Connection ---

def test_scanner_test_connection():
    scanner = client.post("/api/cyber/scanners", json={
        "name": "ZAP Test", "scanner_type": "zap",
        "base_url": "http://zap:8080", "api_key": "k",
    }).json()

    mock_scanner = AsyncMock()
    mock_scanner.test_connection.return_value = True
    mock_scanner.close.return_value = None

    with patch("app.cyber.routes.get_scanner", return_value=mock_scanner):
        resp = client.post(f"/api/cyber/scanners/{scanner['id']}/test")
        assert resp.status_code == 200
        assert resp.json()["ok"] is True

    mock_scanner_fail = AsyncMock()
    mock_scanner_fail.test_connection.return_value = False
    mock_scanner_fail.close.return_value = None

    with patch("app.cyber.routes.get_scanner", return_value=mock_scanner_fail):
        resp = client.post(f"/api/cyber/scanners/{scanner['id']}/test")
        assert resp.status_code == 200
        assert resp.json()["ok"] is False


def test_scanner_test_connection_not_found():
    resp = client.post("/api/cyber/scanners/nonexistent/test")
    assert resp.status_code == 404
