import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, get_db
from app.scheduler.models import JobStatus, ExecutionStatus

# Setup test database
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_scheduler.db"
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

def test_create_job():
    response = client.post(
        "/api/scheduler/jobs",
        json={
            "name": "Test Backup Job",
            "description": "Daily database backup",
            "interval_seconds": 3600,
            "status": "active"
        }
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Test Backup Job"
    assert data["interval_seconds"] == 3600
    assert data["next_run_at"] is not None

def test_list_jobs():
    client.post("/api/scheduler/jobs", json={"name": "Job 1", "interval_seconds": 60})
    client.post("/api/scheduler/jobs", json={"name": "Job 2", "interval_seconds": 60})
    
    response = client.get("/api/scheduler/jobs")
    assert response.status_code == 200
    assert len(response.json()) == 2

def test_trigger_job():
    job_resp = client.post("/api/scheduler/jobs", json={"name": "Trigger Test", "interval_seconds": 60})
    job_id = job_resp.json()["id"]
    
    trigger_resp = client.post(f"/api/scheduler/jobs/{job_id}/trigger")
    assert trigger_resp.status_code == 200
    data = trigger_resp.json()
    assert data["job_id"] == job_id
    assert data["status"] == "running"

def test_scheduler_dashboard():
    client.post("/api/scheduler/jobs", json={"name": "Active Job", "interval_seconds": 60, "status": "active"})
    client.post("/api/scheduler/jobs", json={"name": "Paused Job", "interval_seconds": 60, "status": "paused"})
    response = client.get("/api/scheduler/dashboard")
    assert response.status_code == 200
    data = response.json()
    assert data["total_jobs"] == 2
    assert data["active_jobs"] == 1


def test_pause_and_resume_job():
    job = client.post("/api/scheduler/jobs", json={"name": "Pausable", "interval_seconds": 60}).json()
    paused = client.patch(f"/api/scheduler/jobs/{job['id']}/pause")
    assert paused.status_code == 200
    assert paused.json()["status"] == "paused"
    resumed = client.patch(f"/api/scheduler/jobs/{job['id']}/resume")
    assert resumed.status_code == 200
    assert resumed.json()["status"] == "active"


def test_create_retry_policy():
    job = client.post("/api/scheduler/jobs", json={"name": "Retry Job", "interval_seconds": 60}).json()
    resp = client.post(f"/api/scheduler/jobs/{job['id']}/retry-policy", json={
        "max_retries": 5, "retry_delay_seconds": 30, "strategy": "exponential"
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["max_retries"] == 5
    assert data["strategy"] == "exponential"


def test_retry_policy_is_unique_per_job():
    job = client.post("/api/scheduler/jobs", json={"name": "Unique Retry", "interval_seconds": 60}).json()
    client.post(f"/api/scheduler/jobs/{job['id']}/retry-policy", json={"max_retries": 3})
    resp = client.post(f"/api/scheduler/jobs/{job['id']}/retry-policy", json={"max_retries": 5})
    assert resp.status_code == 400


def test_get_retry_policy():
    job = client.post("/api/scheduler/jobs", json={"name": "Get Retry", "interval_seconds": 60}).json()
    client.post(f"/api/scheduler/jobs/{job['id']}/retry-policy", json={"max_retries": 2})
    resp = client.get(f"/api/scheduler/jobs/{job['id']}/retry-policy")
    assert resp.status_code == 200
    assert resp.json()["max_retries"] == 2


def test_create_cron_trigger():
    job = client.post("/api/scheduler/jobs", json={"name": "Cron Job", "cron_expression": "0 * * * *"}).json()
    resp = client.post("/api/scheduler/cron-triggers", json={
        "job_id": job["id"], "expression": "0 9 * * 1-5", "timezone": "America/Sao_Paulo"
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["expression"] == "0 9 * * 1-5"
    assert data["timezone"] == "America/Sao_Paulo"
    assert data["is_active"] is True


def test_toggle_cron_trigger():
    job = client.post("/api/scheduler/jobs", json={"name": "Toggle Cron", "interval_seconds": 60}).json()
    trigger = client.post("/api/scheduler/cron-triggers", json={"job_id": job["id"], "expression": "*/5 * * * *"}).json()
    resp = client.patch(f"/api/scheduler/cron-triggers/{trigger['id']}/toggle")
    assert resp.status_code == 200
    assert resp.json()["is_active"] is False


def test_cron_trigger_requires_valid_job():
    resp = client.post("/api/scheduler/cron-triggers", json={"job_id": "nonexistent", "expression": "* * * * *"})
    assert resp.status_code == 404


def test_create_recurring_workflow():
    resp = client.post("/api/scheduler/recurring-workflows", json={
        "name": "Nightly Report", "schedule_expression": "0 0 * * *"
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Nightly Report"
    assert data["run_count"] == 0
    assert data["is_active"] is True


def test_list_recurring_workflows():
    client.post("/api/scheduler/recurring-workflows", json={"name": "WF1", "schedule_expression": "0 * * * *"})
    client.post("/api/scheduler/recurring-workflows", json={"name": "WF2", "schedule_expression": "0 * * * *"})
    resp = client.get("/api/scheduler/recurring-workflows")
    assert resp.status_code == 200
    assert len(resp.json()) >= 2


def test_create_agent_routine():
    resp = client.post("/api/scheduler/agent-routines", json={
        "agent_id": "agent-123",
        "name": "Daily Check",
        "schedule_expression": "0 8 * * *",
        "task_prompt": "Check system health and report.",
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Daily Check"
    assert data["is_active"] is True


def test_toggle_agent_routine():
    routine = client.post("/api/scheduler/agent-routines", json={
        "agent_id": "agent-456", "name": "Toggleable", "schedule_expression": "0 * * * *"
    }).json()
    resp = client.patch(f"/api/scheduler/agent-routines/{routine['id']}/toggle")
    assert resp.status_code == 200
    assert resp.json()["is_active"] is False


def test_dashboard_includes_all_counters():
    job = client.post("/api/scheduler/jobs", json={"name": "Dash Job", "interval_seconds": 60}).json()
    client.post("/api/scheduler/cron-triggers", json={"job_id": job["id"], "expression": "* * * * *"})
    client.post("/api/scheduler/recurring-workflows", json={"name": "Dash WF", "schedule_expression": "0 * * * *"})
    client.post("/api/scheduler/agent-routines", json={"agent_id": "a1", "name": "Dash Routine", "schedule_expression": "0 * * * *"})
    resp = client.get("/api/scheduler/dashboard")
    assert resp.status_code == 200
    data = resp.json()
    assert data["cron_triggers_active"] >= 1
    assert data["recurring_workflows_active"] >= 1
    assert data["agent_routines_active"] >= 1
