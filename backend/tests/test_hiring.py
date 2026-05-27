import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, get_db

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_hiring.db"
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


# --- Candidates ---

def test_create_candidate():
    response = client.post(
        "/api/hiring/candidates",
        json={"name": "Senior QA Agent", "role": "QA Manager", "estimated_cost_score": 80},
    )
    assert response.status_code == 201
    assert response.json()["name"] == "Senior QA Agent"


def test_list_candidates():
    client.post("/api/hiring/candidates", json={"name": "C1", "role": "R1"})
    client.post("/api/hiring/candidates", json={"name": "C2", "role": "R2"})
    resp = client.get("/api/hiring/candidates")
    assert resp.status_code == 200
    assert len(resp.json()) == 2


# --- Hire Requests ---

def test_create_hire_request():
    cand = client.post("/api/hiring/candidates", json={"name": "C1", "role": "R1"}).json()
    response = client.post(
        "/api/hiring/hire-requests",
        json={"candidate_id": cand["id"], "justification": "Need more QA coverage"},
    )
    assert response.status_code == 201
    assert response.json()["status"] == "pending"


def test_update_hire_status():
    cand = client.post("/api/hiring/candidates", json={"name": "C2", "role": "R2"}).json()
    req = client.post("/api/hiring/hire-requests", json={"candidate_id": cand["id"], "justification": "J"}).json()
    response = client.patch(f"/api/hiring/hire-requests/{req['id']}/status", params={"status": "approved"})
    assert response.status_code == 200
    assert response.json()["status"] == "approved"
    assert response.json()["processed_at"] is not None


def test_update_hire_status_not_found():
    resp = client.patch("/api/hiring/hire-requests/nonexistent/status", params={"status": "approved"})
    assert resp.status_code == 404


# --- Fire Requests ---

def test_list_fire_requests():
    response = client.get("/api/hiring/fire-requests")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_create_fire_request():
    resp = client.post(
        "/api/hiring/fire-requests",
        json={"agent_id": FAKE_AGENT_ID, "justification": "Performance issues", "performance_data": {"score": 10}},
    )
    assert resp.status_code == 201
    assert resp.json()["status"] == "pending"


def test_approve_fire_request():
    req = client.post(
        "/api/hiring/fire-requests",
        json={"agent_id": FAKE_AGENT_ID, "justification": "Breach"},
    ).json()
    resp = client.patch(f"/api/hiring/fire-requests/{req['id']}/status", params={"status": "approved"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "approved"


# --- Agent Suspensions ---

def test_create_suspension():
    resp = client.post(
        "/api/hiring/suspensions",
        json={"agent_id": FAKE_AGENT_ID, "reason": "Audit in progress", "suspended_by": "manager-001"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "active"
    assert data["agent_id"] == FAKE_AGENT_ID


def test_lift_suspension():
    suspension = client.post(
        "/api/hiring/suspensions",
        json={"agent_id": FAKE_AGENT_ID, "reason": "Temp ban"},
    ).json()
    resp = client.patch(f"/api/hiring/suspensions/{suspension['id']}/lift")
    assert resp.status_code == 200
    assert resp.json()["status"] == "lifted"
    assert resp.json()["lifted_at"] is not None


def test_lift_suspension_not_found():
    resp = client.patch("/api/hiring/suspensions/nonexistent/lift")
    assert resp.status_code == 404


def test_list_suspensions():
    client.post("/api/hiring/suspensions", json={"agent_id": FAKE_AGENT_ID, "reason": "R1"})
    client.post("/api/hiring/suspensions", json={"agent_id": FAKE_AGENT_ID, "reason": "R2"})
    resp = client.get("/api/hiring/suspensions")
    assert resp.status_code == 200
    assert len(resp.json()) == 2


# --- Department Proposals ---

def test_create_department_proposal():
    resp = client.post(
        "/api/hiring/department-proposals",
        json={"name": "AI Research", "description": "Focus on LLM R&D", "headcount_target": 5, "budget_estimate": 50000},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "AI Research"
    assert data["status"] == "pending"
    assert data["headcount_target"] == 5


def test_approve_department_proposal():
    proposal = client.post(
        "/api/hiring/department-proposals", json={"name": "New Dept"}
    ).json()
    resp = client.patch(f"/api/hiring/department-proposals/{proposal['id']}/decide", params={"status": "approved"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "approved"
    assert resp.json()["decided_at"] is not None


def test_reject_department_proposal():
    proposal = client.post(
        "/api/hiring/department-proposals", json={"name": "Bad Dept"}
    ).json()
    resp = client.patch(f"/api/hiring/department-proposals/{proposal['id']}/decide", params={"status": "rejected"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "rejected"


def test_list_department_proposals():
    client.post("/api/hiring/department-proposals", json={"name": "D1"})
    client.post("/api/hiring/department-proposals", json={"name": "D2"})
    resp = client.get("/api/hiring/department-proposals")
    assert resp.status_code == 200
    assert len(resp.json()) == 2


# --- Capacity Reports ---

def test_create_capacity_report():
    resp = client.post(
        "/api/hiring/capacity-reports",
        json={"department": "Engineering", "agent_count_current": 5, "agent_count_needed": 8, "utilization_rate": 85},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["department"] == "Engineering"
    assert data["utilization_rate"] == 85


def test_list_capacity_reports():
    client.post("/api/hiring/capacity-reports", json={"agent_count_current": 1, "agent_count_needed": 2})
    client.post("/api/hiring/capacity-reports", json={"agent_count_current": 3, "agent_count_needed": 4})
    resp = client.get("/api/hiring/capacity-reports")
    assert resp.status_code == 200
    assert len(resp.json()) == 2


# --- Bottleneck Reports ---

def test_create_bottleneck_report():
    resp = client.post(
        "/api/hiring/bottleneck-reports",
        json={
            "department": "QA",
            "bottleneck_type": "overload",
            "description": "QA is overwhelmed",
            "severity": "high",
            "affected_agents": ["agent-1", "agent-2"],
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["bottleneck_type"] == "overload"
    assert len(data["affected_agents"]) == 2


def test_list_bottleneck_reports():
    client.post("/api/hiring/bottleneck-reports", json={"bottleneck_type": "skill_gap", "description": "D1"})
    resp = client.get("/api/hiring/bottleneck-reports")
    assert resp.status_code == 200
    assert len(resp.json()) == 1


# --- Agent Factory Runs ---

def test_create_factory_run():
    resp = client.post(
        "/api/hiring/factory-runs",
        json={"template_name": "senior-backend", "config_json": {"model": "claude-opus-4-7"}},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["template_name"] == "senior-backend"
    assert data["status"] == "pending"


def test_start_factory_run():
    run = client.post("/api/hiring/factory-runs", json={"template_name": "qa-agent"}).json()
    resp = client.post(f"/api/hiring/factory-runs/{run['id']}/start")
    assert resp.status_code == 200
    assert resp.json()["status"] == "running"
    assert resp.json()["started_at"] is not None


def test_complete_factory_run():
    run = client.post("/api/hiring/factory-runs", json={"template_name": "data-agent"}).json()
    client.post(f"/api/hiring/factory-runs/{run['id']}/start")
    resp = client.post(f"/api/hiring/factory-runs/{run['id']}/complete", params={"agents_created": 3})
    assert resp.status_code == 200
    assert resp.json()["status"] == "completed"
    assert resp.json()["agents_created"] == 3
    assert resp.json()["finished_at"] is not None


def test_list_factory_runs():
    client.post("/api/hiring/factory-runs", json={"template_name": "t1"})
    client.post("/api/hiring/factory-runs", json={"template_name": "t2"})
    resp = client.get("/api/hiring/factory-runs")
    assert resp.status_code == 200
    assert len(resp.json()) == 2
