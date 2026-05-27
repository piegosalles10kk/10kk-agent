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


def test_create_human_question(client):
    response = client.post("/api/human-questions", json={"question": "Should I proceed?", "context": "Risky operation"})
    assert response.status_code == 201
    data = response.json()
    assert data["question"] == "Should I proceed?"
    assert data["status"] == "pending"
    assert data["answer"] is None


def test_answer_human_question(client):
    q = client.post("/api/human-questions", json={"question": "Proceed?"}).json()
    response = client.post(f"/api/human-questions/{q['id']}/answer", json={"answer": "Yes, proceed"})
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "answered"
    assert data["answer"] == "Yes, proceed"


def test_answered_question_has_timestamp(client):
    q = client.post("/api/human-questions", json={"question": "Ready?"}).json()
    result = client.post(f"/api/human-questions/{q['id']}/answer", json={"answer": "Yes"}).json()
    assert result["answered_at"] is not None


def test_create_approval_request(client):
    response = client.post("/api/approval-requests", json={"action_type": "deploy", "description": "Deploy to prod", "risk_level": "high"})
    assert response.status_code == 201
    data = response.json()
    assert data["action_type"] == "deploy"
    assert data["status"] == "pending"
    assert data["risk_level"] == "high"


def test_approve_request(client):
    req = client.post("/api/approval-requests", json={"action_type": "restart", "risk_level": "medium"}).json()
    response = client.post(f"/api/approval-requests/{req['id']}/approve", json={"reason": "Looks safe"})
    assert response.status_code == 200
    assert response.json()["status"] == "approved"


def test_reject_request(client):
    req = client.post("/api/approval-requests", json={"action_type": "delete", "risk_level": "critical"}).json()
    response = client.post(f"/api/approval-requests/{req['id']}/reject", json={"reason": "Too risky"})
    assert response.status_code == 200
    assert response.json()["status"] == "rejected"


def test_approved_request_has_decided_at(client):
    req = client.post("/api/approval-requests", json={"action_type": "patch"}).json()
    result = client.post(f"/api/approval-requests/{req['id']}/approve", json={"reason": "OK"}).json()
    assert result["decided_at"] is not None


def test_create_workflow_interrupt(client):
    response = client.post("/api/workflow-interrupts", json={
        "workflow_run_id": "wf-1", "interrupt_type": "human_question", "reference_id": "q-1"
    })
    assert response.status_code == 201
    assert response.json()["status"] == "open"


def test_resolve_workflow_interrupt(client):
    interrupt = client.post("/api/workflow-interrupts", json={
        "workflow_run_id": "wf-1", "interrupt_type": "approval_required", "reference_id": "a-1"
    }).json()
    response = client.post(f"/api/workflow-interrupts/{interrupt['id']}/resolve")
    assert response.status_code == 200
    assert response.json()["status"] == "resolved"


def test_pending_approvals_filter_by_status(client):
    client.post("/api/approval-requests", json={"action_type": "read"})
    req = client.post("/api/approval-requests", json={"action_type": "write"}).json()
    client.post(f"/api/approval-requests/{req['id']}/approve", json={"reason": "ok"})
    pending = client.get("/api/approval-requests?status=pending").json()
    assert all(r["status"] == "pending" for r in pending)
