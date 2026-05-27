import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, get_db

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_onboarding.db"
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

def make_session():
    return client.post("/api/bootstrap/sessions", json={"user_context": {"industry": "tech"}}).json()


def make_blueprint(org_name="TechCorp AI"):
    return client.post(
        "/api/bootstrap/blueprints",
        json={
            "org_name": org_name,
            "description": "A tech company",
            "departments": [{"name": "Engineering", "teams": [{"name": "Backend", "agents": ["Dev Lead"]}]}],
            "goals": ["ship fast", "high quality"],
        },
    ).json()


# --- Bootstrap Status ---

def test_bootstrap_status():
    resp = client.get("/api/bootstrap/status")
    assert resp.status_code == 200
    data = resp.json()
    assert "needs_onboarding" in data
    assert "has_llm" in data
    assert "org_count" in data
    assert "agent_count" in data
    assert data["needs_onboarding"] is True


# --- Onboarding Sessions ---

def test_create_session():
    resp = client.post("/api/bootstrap/sessions", json={"user_context": {"industry": "fintech"}})
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "active"
    assert data["user_context"]["industry"] == "fintech"


def test_list_sessions():
    make_session()
    make_session()
    resp = client.get("/api/bootstrap/sessions")
    assert resp.status_code == 200
    assert len(resp.json()) == 2


def test_get_session():
    session = make_session()
    resp = client.get(f"/api/bootstrap/sessions/{session['id']}")
    assert resp.status_code == 200
    assert resp.json()["id"] == session["id"]


def test_get_session_not_found():
    resp = client.get("/api/bootstrap/sessions/nonexistent")
    assert resp.status_code == 404


def test_complete_session():
    session = make_session()
    resp = client.patch(f"/api/bootstrap/sessions/{session['id']}/complete")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "completed"
    assert data["completed_at"] is not None


# --- Onboarding Messages ---

def test_add_message_to_session():
    session = make_session()
    resp = client.post(
        f"/api/bootstrap/sessions/{session['id']}/messages",
        json={"role": "user", "content": "I want to build a SaaS company"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["role"] == "user"
    assert data["session_id"] == session["id"]


def test_add_assistant_message():
    session = make_session()
    client.post(f"/api/bootstrap/sessions/{session['id']}/messages", json={"role": "user", "content": "Hello"})
    resp = client.post(
        f"/api/bootstrap/sessions/{session['id']}/messages",
        json={"role": "assistant", "content": "Hi! Tell me about your company."},
    )
    assert resp.status_code == 201
    assert resp.json()["role"] == "assistant"


def test_list_messages():
    session = make_session()
    client.post(f"/api/bootstrap/sessions/{session['id']}/messages", json={"role": "user", "content": "Msg 1"})
    client.post(f"/api/bootstrap/sessions/{session['id']}/messages", json={"role": "assistant", "content": "Msg 2"})
    resp = client.get(f"/api/bootstrap/sessions/{session['id']}/messages")
    assert resp.status_code == 200
    assert len(resp.json()) == 2


def test_add_message_session_not_found():
    resp = client.post("/api/bootstrap/sessions/nonexistent/messages", json={"role": "user", "content": "x"})
    assert resp.status_code == 404


# --- Blueprint Generation ---

def test_generate_blueprint_from_session():
    session = make_session()
    resp = client.post(
        f"/api/bootstrap/sessions/{session['id']}/generate-blueprint",
        json={"company_description": "Software company focused on AI tools", "goals": ["scale fast"]},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "draft"
    assert data["session_id"] == session["id"]
    assert len(data["departments"]) > 0


def test_generate_blueprint_standalone():
    resp = client.post(
        "/api/bootstrap/generate-blueprint",
        json={"company_description": "Healthcare tech company", "goals": ["patient safety"]},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "draft"
    assert data["org_name"] != ""


# --- Company Blueprints ---

def test_create_blueprint():
    bp = make_blueprint()
    assert bp["status"] == "draft"
    assert bp["org_name"] == "TechCorp AI"
    assert len(bp["goals"]) == 2


def test_list_blueprints():
    make_blueprint("Corp A")
    make_blueprint("Corp B")
    resp = client.get("/api/bootstrap/blueprints")
    assert resp.status_code == 200
    assert len(resp.json()) == 2


def test_get_blueprint_not_found():
    resp = client.get("/api/bootstrap/blueprints/nonexistent")
    assert resp.status_code == 404


def test_approve_blueprint():
    bp = make_blueprint()
    resp = client.patch(f"/api/bootstrap/blueprints/{bp['id']}/approve")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "approved"
    assert data["approved_at"] is not None


def test_reject_blueprint():
    bp = make_blueprint()
    resp = client.patch(f"/api/bootstrap/blueprints/{bp['id']}/reject")
    assert resp.status_code == 200
    assert resp.json()["status"] == "rejected"


# --- Blueprint Diagrams ---

def test_add_diagram_to_blueprint():
    bp = make_blueprint()
    resp = client.post(
        f"/api/bootstrap/blueprints/{bp['id']}/diagrams",
        json={"diagram_type": "mermaid", "content": "graph TD\n  A --> B"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["diagram_type"] == "mermaid"
    assert data["blueprint_id"] == bp["id"]


def test_list_diagrams():
    bp = make_blueprint()
    client.post(f"/api/bootstrap/blueprints/{bp['id']}/diagrams", json={"diagram_type": "mermaid", "content": "A-->B"})
    client.post(f"/api/bootstrap/blueprints/{bp['id']}/diagrams", json={"diagram_type": "json", "content": "{}"})
    resp = client.get(f"/api/bootstrap/blueprints/{bp['id']}/diagrams")
    assert resp.status_code == 200
    assert len(resp.json()) == 2


# --- Bootstrap Runs ---

def test_apply_blueprint_requires_approval():
    bp = make_blueprint()
    resp = client.post(f"/api/bootstrap/blueprints/{bp['id']}/apply")
    assert resp.status_code == 400
    assert "approved" in resp.json()["detail"].lower()


def test_apply_approved_blueprint():
    bp = make_blueprint()
    client.patch(f"/api/bootstrap/blueprints/{bp['id']}/approve")
    resp = client.post(f"/api/bootstrap/blueprints/{bp['id']}/apply")
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] in ("completed", "failed")  # may fail without LLM model
    assert data["blueprint_id"] == bp["id"]


def test_get_bootstrap_run():
    bp = make_blueprint()
    client.patch(f"/api/bootstrap/blueprints/{bp['id']}/approve")
    run = client.post(f"/api/bootstrap/blueprints/{bp['id']}/apply").json()
    resp = client.get(f"/api/bootstrap/bootstrap-runs/{run['id']}")
    assert resp.status_code == 200
    assert resp.json()["id"] == run["id"]


def test_list_bootstrap_runs():
    bp = make_blueprint()
    client.patch(f"/api/bootstrap/blueprints/{bp['id']}/approve")
    client.post(f"/api/bootstrap/blueprints/{bp['id']}/apply")
    resp = client.get("/api/bootstrap/bootstrap-runs")
    assert resp.status_code == 200
    assert len(resp.json()) >= 1


# --- Model Optimization Runs ---

def test_create_optimization_run():
    resp = client.post(
        "/api/bootstrap/optimization-runs",
        json={
            "optimization_type": "cost",
            "before_config": {"model": "claude-opus-4-7"},
            "after_config": {"model": "claude-haiku-4-5"},
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["optimization_type"] == "cost"
    assert data["status"] == "pending"


def test_list_optimization_runs():
    client.post("/api/bootstrap/optimization-runs", json={"optimization_type": "routing"})
    client.post("/api/bootstrap/optimization-runs", json={"optimization_type": "performance"})
    resp = client.get("/api/bootstrap/optimization-runs")
    assert resp.status_code == 200
    assert len(resp.json()) == 2
