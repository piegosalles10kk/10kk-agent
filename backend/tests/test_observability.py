import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, get_db

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_observability.db"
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

FAKE_AGENT_ID = "00000000-0000-0000-0000-000000000001"


# --- helpers ---

def make_audit_log(actor="agent-001", action="CREATE_AGENT"):
    return client.post(
        "/api/observability/audit",
        json={"actor_id": actor, "actor_type": "agent", "action": action, "resource_type": "agent"},
    ).json()


# --- Audit Logs ---

def test_create_audit_log():
    resp = client.post(
        "/api/observability/audit",
        json={
            "actor_id": "agent-001",
            "actor_type": "agent",
            "action": "EXECUTE_COMMAND",
            "resource_type": "host",
            "resource_id": "host-42",
            "status": "success",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["action"] == "EXECUTE_COMMAND"
    assert data["status"] == "success"


def test_list_audit_logs():
    make_audit_log(actor="agent-001", action="CREATE_AGENT")
    make_audit_log(actor="agent-002", action="DELETE_FILE")
    resp = client.get("/api/observability/audit")
    assert resp.status_code == 200
    assert len(resp.json()) == 2


def test_filter_audit_by_actor():
    make_audit_log(actor="agent-A")
    make_audit_log(actor="agent-B")
    resp = client.get("/api/observability/audit?actor_id=agent-A")
    assert resp.status_code == 200
    assert all(log["actor_id"] == "agent-A" for log in resp.json())


def test_filter_audit_by_action():
    make_audit_log(action="SSH_EXEC")
    make_audit_log(action="READ_FILE")
    resp = client.get("/api/observability/audit?action=SSH_EXEC")
    assert resp.status_code == 200
    assert all(log["action"] == "SSH_EXEC" for log in resp.json())


def test_audit_log_is_append_only():
    # Audit logs have no PUT or DELETE — they return 404 or 405 (no such route)
    log = make_audit_log()
    resp_put = client.put(f"/api/observability/audit/{log['id']}", json={})
    assert resp_put.status_code in (404, 405)
    resp_del = client.delete(f"/api/observability/audit/{log['id']}")
    assert resp_del.status_code in (404, 405)


# --- System Metrics ---

def test_record_system_metric():
    resp = client.post(
        "/api/observability/metrics/system",
        json={"name": "cpu_usage", "value": 72.5, "unit": "%"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "cpu_usage"
    assert data["value"] == 72.5


def test_list_system_metrics():
    client.post("/api/observability/metrics/system", json={"name": "cpu_usage", "value": 50.0})
    client.post("/api/observability/metrics/system", json={"name": "memory_usage", "value": 4096.0, "unit": "MB"})
    resp = client.get("/api/observability/metrics/system")
    assert resp.status_code == 200
    assert len(resp.json()) == 2


def test_filter_system_metrics_by_name():
    client.post("/api/observability/metrics/system", json={"name": "cpu_usage", "value": 10.0})
    client.post("/api/observability/metrics/system", json={"name": "api_latency", "value": 200.0})
    resp = client.get("/api/observability/metrics/system?name=cpu_usage")
    assert resp.status_code == 200
    assert all(m["name"] == "cpu_usage" for m in resp.json())


# --- Agent Metrics ---

def test_record_agent_metric():
    resp = client.post(
        "/api/observability/metrics/agents",
        json={
            "agent_id": FAKE_AGENT_ID,
            "tasks_completed": 42,
            "tokens_used": 100000,
            "success_rate": 0.95,
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["tasks_completed"] == 42
    assert data["success_rate"] == 0.95


def test_list_agent_metrics_filtered():
    client.post("/api/observability/metrics/agents", json={"agent_id": FAKE_AGENT_ID, "tasks_completed": 5})
    client.post("/api/observability/metrics/agents", json={"agent_id": "other-agent", "tasks_completed": 10})
    resp = client.get(f"/api/observability/metrics/agents?agent_id={FAKE_AGENT_ID}")
    assert resp.status_code == 200
    assert len(resp.json()) == 1
    assert resp.json()[0]["agent_id"] == FAKE_AGENT_ID


# --- Dashboard ---

def test_dashboard_returns_structure():
    resp = client.get("/api/observability/dashboard")
    assert resp.status_code == 200
    data = resp.json()
    assert "agents_total" in data
    assert "agents_active" in data
    assert "audit_logs_today" in data
    assert "system_metrics_latest" in data
    assert "incidents_open" in data
    assert "budget_alerts_active" in data
    assert "scheduler_jobs_active" in data
    assert "mcp_servers_active" in data
    assert "rag_indexes_active" in data
    assert "hire_requests_pending" in data
    assert "vulnerabilities_critical" in data
    assert "policies_active" in data


def test_dashboard_counts_audit_logs_today():
    make_audit_log()
    make_audit_log()
    resp = client.get("/api/observability/dashboard")
    assert resp.status_code == 200
    assert resp.json()["audit_logs_today"] == 2


def test_dashboard_system_metrics_latest():
    client.post("/api/observability/metrics/system", json={"name": "cpu_usage", "value": 80.0})
    client.post("/api/observability/metrics/system", json={"name": "memory_usage", "value": 2048.0})
    resp = client.get("/api/observability/dashboard")
    assert resp.status_code == 200
    names = [m["name"] for m in resp.json()["system_metrics_latest"]]
    assert "cpu_usage" in names
    assert "memory_usage" in names
