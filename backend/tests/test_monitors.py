import json
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def _docker_config(container: str = "backend") -> str:
    return json.dumps({"container": container, "tail": 50})


def _shell_config(command: str = "echo hello") -> str:
    return json.dumps({"command": command})


def _ssh_config(host_id: str = "h1") -> str:
    return json.dumps({"host_id": host_id, "command": "tail -n 50 /var/log/syslog"})


# ── CRUD ──────────────────────────────────────────────────────────────────────

def test_create_monitor_docker(client):
    resp = client.post("/api/monitors", json={
        "name": "Backend Logs",
        "log_source": "docker",
        "connection_config": _docker_config(),
        "interval_seconds": 120,
    })

    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Backend Logs"
    assert data["status"] == "active"
    assert data["log_source"] == "docker"


def test_create_monitor_shell(client):
    resp = client.post("/api/monitors", json={
        "name": "CPU Monitor",
        "log_source": "shell",
        "connection_config": _shell_config("top -bn1"),
        "interval_seconds": 60,
    })

    assert resp.status_code == 201


def test_create_monitor_invalid_json_config(client):
    resp = client.post("/api/monitors", json={
        "name": "Bad",
        "log_source": "shell",
        "connection_config": "not-json",
    })

    assert resp.status_code == 422


def test_list_monitors(client):
    client.post("/api/monitors", json={"name": "A", "log_source": "shell", "connection_config": _shell_config()})
    client.post("/api/monitors", json={"name": "B", "log_source": "docker", "connection_config": _docker_config()})

    resp = client.get("/api/monitors")

    assert resp.status_code == 200
    assert len(resp.json()) == 2


def test_list_monitors_filtered_by_project(client):
    project = client.post("/api/projects", json={"name": "Proj"}).json()
    client.post("/api/monitors", json={
        "name": "Proj Monitor",
        "log_source": "shell",
        "connection_config": _shell_config(),
        "project_id": project["id"],
    })
    client.post("/api/monitors", json={"name": "Global", "log_source": "shell", "connection_config": _shell_config()})

    resp = client.get(f"/api/monitors?project_id={project['id']}")

    assert resp.status_code == 200
    assert len(resp.json()) == 1
    assert resp.json()[0]["name"] == "Proj Monitor"


def test_get_monitor(client):
    monitor = client.post("/api/monitors", json={
        "name": "M", "log_source": "shell", "connection_config": _shell_config()
    }).json()

    resp = client.get(f"/api/monitors/{monitor['id']}")

    assert resp.status_code == 200
    assert resp.json()["id"] == monitor["id"]


def test_get_monitor_not_found(client):
    resp = client.get("/api/monitors/nonexistent")

    assert resp.status_code == 404


def test_update_monitor_pause(client):
    monitor = client.post("/api/monitors", json={
        "name": "M", "log_source": "shell", "connection_config": _shell_config()
    }).json()

    resp = client.patch(f"/api/monitors/{monitor['id']}", json={"status": "paused", "interval_seconds": 600})

    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "paused"
    assert data["interval_seconds"] == 600


def test_delete_monitor(client):
    monitor = client.post("/api/monitors", json={
        "name": "Del", "log_source": "shell", "connection_config": _shell_config()
    }).json()

    resp = client.delete(f"/api/monitors/{monitor['id']}")

    assert resp.status_code == 204
    assert client.get(f"/api/monitors/{monitor['id']}").status_code == 404


# ── Manual Trigger ────────────────────────────────────────────────────────────

def test_trigger_docker_monitor_no_anomaly(client):
    monitor = client.post("/api/monitors", json={
        "name": "Docker M",
        "log_source": "docker",
        "connection_config": _docker_config("myapp"),
    }).json()

    _clean_log = "2026-01-01 INFO Server started\n2026-01-01 INFO Request processed"
    _analysis = '{"anomalies_found": false, "summary": "All ok", "critical": false, "details": []}'

    with patch("app.monitors.service._pull_docker_logs", return_value=_clean_log), \
         patch("app.monitors.service.call_llm_text", return_value=(_analysis, 10)):
        resp = client.post(f"/api/monitors/{monitor['id']}/run")

    assert resp.status_code == 200
    data = resp.json()
    assert data["anomalies_found"] is False
    assert data["alerted"] is False
    assert _clean_log[:100] in data["log_snippet"]


def test_trigger_shell_monitor_with_anomaly(client):
    monitor = client.post("/api/monitors", json={
        "name": "Shell M",
        "log_source": "shell",
        "connection_config": _shell_config("dmesg | tail -50"),
    }).json()

    _error_log = "ERROR: kernel: Out of memory, process killed"
    _analysis = '{"anomalies_found": true, "summary": "OOM killer triggered", "critical": true, "details": ["process killed"]}'

    with patch("app.monitors.service._pull_shell_logs", return_value=_error_log), \
         patch("app.monitors.service.call_llm_text", return_value=(_analysis, 15)):
        resp = client.post(f"/api/monitors/{monitor['id']}/run")

    assert resp.status_code == 200
    data = resp.json()
    assert data["anomalies_found"] is True
    assert data["analysis"] == _analysis

    # last_anomaly should be set
    updated = client.get(f"/api/monitors/{monitor['id']}").json()
    assert updated["last_anomaly"] is not None


def test_trigger_monitor_anomaly_alerts_team(client):
    # Setup org stack with a team and its chat thread
    org = client.post("/api/organizations", json={"name": "DevCo"}).json()
    dept = client.post("/api/departments", json={"organization_id": org["id"], "name": "Ops"}).json()
    team = client.post("/api/teams", json={"department_id": dept["id"], "name": "DevOps", "team_type": "operations"}).json()
    # Create a chat thread for this team
    thread = client.post("/api/chats", json={"title": "DevOps Room", "target_team_id": team["id"]}).json()

    monitor = client.post("/api/monitors", json={
        "name": "Alert M",
        "log_source": "shell",
        "connection_config": _shell_config(),
        "alert_team_id": team["id"],
    }).json()

    _error_log = "CRITICAL: disk full /dev/sda1"
    _analysis = '{"anomalies_found": true, "summary": "Disk full", "critical": true, "details": ["disk full"]}'

    with patch("app.monitors.service._pull_shell_logs", return_value=_error_log), \
         patch("app.monitors.service.call_llm_text", return_value=(_analysis, 10)):
        resp = client.post(f"/api/monitors/{monitor['id']}/run")

    assert resp.status_code == 200
    assert resp.json()["alerted"] is True

    # Verify message was posted to the thread
    messages = client.get(f"/api/chats/{thread['id']}/messages").json()
    alert_msgs = [m for m in messages if "Alert" in m["content"]]
    assert len(alert_msgs) >= 1


def test_trigger_paused_monitor_returns_400(client):
    monitor = client.post("/api/monitors", json={
        "name": "Paused", "log_source": "shell", "connection_config": _shell_config()
    }).json()
    client.patch(f"/api/monitors/{monitor['id']}", json={"status": "paused"})

    resp = client.post(f"/api/monitors/{monitor['id']}/run")

    assert resp.status_code == 400


def test_trigger_monitor_llm_unavailable_graceful(client):
    """When LLM is not configured, monitor runs without anomaly detection (graceful degradation)."""
    monitor = client.post("/api/monitors", json={
        "name": "NoLLM",
        "log_source": "shell",
        "connection_config": _shell_config("echo test"),
    }).json()

    with patch("app.monitors.service._pull_shell_logs", return_value="some log"), \
         patch("app.monitors.service.call_llm_text", side_effect=Exception("LLM not configured")):
        resp = client.post(f"/api/monitors/{monitor['id']}/run")

    assert resp.status_code == 200
    data = resp.json()
    assert data["anomalies_found"] is False


# ── Run History ───────────────────────────────────────────────────────────────

def test_list_runs_history(client):
    monitor = client.post("/api/monitors", json={
        "name": "History",
        "log_source": "shell",
        "connection_config": _shell_config(),
    }).json()

    _analysis = '{"anomalies_found": false, "summary": "ok", "critical": false, "details": []}'
    with patch("app.monitors.service._pull_shell_logs", return_value="log"), \
         patch("app.monitors.service.call_llm_text", return_value=(_analysis, 5)):
        client.post(f"/api/monitors/{monitor['id']}/run")
        client.post(f"/api/monitors/{monitor['id']}/run")

    resp = client.get(f"/api/monitors/{monitor['id']}/runs")

    assert resp.status_code == 200
    assert len(resp.json()) == 2


def test_last_run_at_updated_after_trigger(client):
    monitor = client.post("/api/monitors", json={
        "name": "RunAt",
        "log_source": "shell",
        "connection_config": _shell_config(),
    }).json()
    assert monitor["last_run_at"] is None

    _analysis = '{"anomalies_found": false, "summary": "ok", "critical": false, "details": []}'
    with patch("app.monitors.service._pull_shell_logs", return_value="log"), \
         patch("app.monitors.service.call_llm_text", return_value=(_analysis, 5)):
        client.post(f"/api/monitors/{monitor['id']}/run")

    updated = client.get(f"/api/monitors/{monitor['id']}").json()
    assert updated["last_run_at"] is not None
