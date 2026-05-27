import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app


@pytest.fixture()
def client():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_create_incident(client):
    response = client.post("/api/itil/incidents", json={"title": "DB down", "priority": "p0", "severity": "critical"})
    assert response.status_code == 201
    assert response.json()["status"] == "open"


def test_resolve_incident(client):
    inc = client.post("/api/itil/incidents", json={"title": "Network issue"}).json()
    response = client.post(f"/api/itil/incidents/{inc['id']}/resolve")
    assert response.status_code == 200
    assert response.json()["status"] == "resolved"


def test_resolved_incident_has_timestamp(client):
    inc = client.post("/api/itil/incidents", json={"title": "Slow API"}).json()
    result = client.post(f"/api/itil/incidents/{inc['id']}/resolve").json()
    assert result["resolved_at"] is not None


def test_create_change_request(client):
    response = client.post("/api/itil/change-requests", json={"title": "Update config", "risk_level": "low"})
    assert response.status_code == 201
    assert response.json()["status"] == "draft"


def test_approve_change_request(client):
    cr = client.post("/api/itil/change-requests", json={"title": "Patch DB"}).json()
    response = client.post(f"/api/itil/change-requests/{cr['id']}/approve")
    assert response.status_code == 200
    assert response.json()["status"] == "approved"


def test_implement_change_request(client):
    cr = client.post("/api/itil/change-requests", json={"title": "Deploy v2"}).json()
    client.post(f"/api/itil/change-requests/{cr['id']}/approve")
    response = client.post(f"/api/itil/change-requests/{cr['id']}/implement")
    assert response.status_code == 200
    assert response.json()["status"] == "implemented"
    assert response.json()["implemented_at"] is not None


def test_create_service_request(client):
    response = client.post("/api/itil/service-requests", json={"title": "Add user", "category": "access"})
    assert response.status_code == 201
    assert response.json()["status"] == "open"


def test_close_service_request(client):
    sr = client.post("/api/itil/service-requests", json={"title": "Reset password"}).json()
    response = client.post(f"/api/itil/service-requests/{sr['id']}/close")
    assert response.status_code == 200
    assert response.json()["status"] == "closed"


def test_create_runbook(client):
    response = client.post("/api/itil/runbooks", json={"name": "Incident Response", "trigger_type": "incident"})
    assert response.status_code == 201
    assert response.json()["is_active"] is True


def test_create_runbook_step(client):
    rb = client.post("/api/itil/runbooks", json={"name": "Restart Service"}).json()
    response = client.post(f"/api/itil/runbooks/{rb['id']}/steps", json={
        "step_order": 1, "action_type": "ssh_command", "description": "Restart backend"
    })
    assert response.status_code == 201
    assert response.json()["step_order"] == 1


def test_create_postmortem(client):
    response = client.post("/api/itil/postmortems", json={
        "title": "DB outage postmortem", "root_cause": "Memory exhaustion"
    })
    assert response.status_code == 201
    assert response.json()["title"] == "DB outage postmortem"


def test_create_operational_event(client):
    response = client.post("/api/itil/operational-events", json={
        "event_type": "deployment", "description": "v2 deployed", "severity": "info"
    })
    assert response.status_code == 201
    assert response.json()["event_type"] == "deployment"


def test_itil_dashboard_returns_counts(client):
    client.post("/api/itil/incidents", json={"title": "Inc 1"})
    client.post("/api/itil/incidents", json={"title": "Inc 2"})
    response = client.get("/api/itil/dashboard")
    assert response.status_code == 200
    data = response.json()
    assert "incidents_open" in data
    assert data["incidents_open"] >= 2


# Problems
def test_create_problem(client):
    response = client.post("/api/itil/problems", json={"title": "Recurrent DB timeouts"})
    assert response.status_code == 201
    assert response.json()["status"] == "open"


def test_problem_update_status(client):
    problem = client.post("/api/itil/problems", json={"title": "Memory leak"}).json()
    response = client.patch(f"/api/itil/problems/{problem['id']}", json={"status": "under_investigation"})
    assert response.status_code == 200
    assert response.json()["status"] == "under_investigation"


def test_resolve_problem(client):
    problem = client.post("/api/itil/problems", json={"title": "Auth failures"}).json()
    response = client.post(f"/api/itil/problems/{problem['id']}/resolve")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "resolved"
    assert data["resolved_at"] is not None


def test_problem_links_incidents(client):
    inc = client.post("/api/itil/incidents", json={"title": "Related Inc"}).json()
    response = client.post("/api/itil/problems", json={
        "title": "Root cause investigation",
        "related_incident_ids": [inc["id"]],
    })
    assert response.status_code == 201
    assert inc["id"] in response.json()["related_incident_ids"]


def test_list_problems(client):
    client.post("/api/itil/problems", json={"title": "P1"})
    client.post("/api/itil/problems", json={"title": "P2"})
    response = client.get("/api/itil/problems")
    assert response.status_code == 200
    assert len(response.json()) >= 2


# SLA Policies
def test_create_sla_policy(client):
    response = client.post("/api/itil/sla-policies", json={
        "name": "P0 SLA", "priority": "p0",
        "response_time_minutes": 15, "resolution_time_minutes": 60,
    })
    assert response.status_code == 201
    data = response.json()
    assert data["priority"] == "p0"
    assert data["is_active"] is True


def test_toggle_sla_policy(client):
    policy = client.post("/api/itil/sla-policies", json={"name": "P2 SLA", "priority": "p2"}).json()
    response = client.patch(f"/api/itil/sla-policies/{policy['id']}/toggle")
    assert response.status_code == 200
    assert response.json()["is_active"] is False


def test_dashboard_includes_problems_and_sla(client):
    client.post("/api/itil/problems", json={"title": "Dash problem"})
    client.post("/api/itil/sla-policies", json={"name": "Dash SLA", "priority": "p1"})
    response = client.get("/api/itil/dashboard")
    assert response.status_code == 200
    data = response.json()
    assert "problems_open" in data
    assert "sla_policies_active" in data
    assert data["problems_open"] >= 1
    assert data["sla_policies_active"] >= 1
