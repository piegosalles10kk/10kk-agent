import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.chat.models import AgentInstructionMemory
from app.database import Base, get_db
from app.main import app


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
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


def create_valid_model(client: TestClient) -> str:
    provider = client.post(
        "/api/settings/llm/providers",
        json={"name": "OpenAI", "provider_type": "openai", "api_key": "sk-test-123456"},
    ).json()
    client.post(f"/api/settings/llm/providers/{provider['id']}/validate")
    return client.get("/api/settings/llm/models").json()[0]["id"]


def create_agent_stack(client: TestClient):
    organization = client.post("/api/organizations", json={"name": "10 KK AI Company"}).json()
    department = client.post(
        "/api/departments",
        json={"organization_id": organization["id"], "name": "QA", "mission": "Quality"},
    ).json()
    team = client.post(
        "/api/teams",
        json={"department_id": department["id"], "name": "Browser QA", "objective": "Test", "team_type": "qa"},
    ).json()
    role = client.post(
        "/api/roles",
        json={"organization_id": organization["id"], "name": "QA Manager"},
    ).json()
    model_id = create_valid_model(client)
    agent = client.post(
        "/api/agents",
        json={"team_id": team["id"], "role_id": role["id"], "model_id": model_id, "name": "QA Manager"},
    ).json()
    return organization, team, agent, role, model_id


def test_create_operational_chat(client):
    _, _, agent, _, _ = create_agent_stack(client)

    response = client.post(
        "/api/chats",
        json={"title": "QA DM", "thread_type": "operational", "target_agent_id": agent["id"]},
    )

    assert response.status_code == 201
    assert response.json()["target_agent_id"] == agent["id"]


def test_create_training_chat(client):
    _, _, agent, _, _ = create_agent_stack(client)

    response = client.post(f"/api/agents/{agent['id']}/training-sessions", json={})

    assert response.status_code == 201
    assert response.json()["agent_id"] == agent["id"]


def test_chat_message_persists(client):
    _, _, agent, _, _ = create_agent_stack(client)
    thread = client.post("/api/chats", json={"title": "DM", "target_agent_id": agent["id"]}).json()

    response = client.post(
        f"/api/chats/{thread['id']}/messages",
        json={"sender_type": "user", "content": "Run smoke tests"},
    )
    messages = client.get(f"/api/chats/{thread['id']}/messages").json()

    assert response.status_code == 201
    assert len(messages) == 2
    assert messages[0]["content"] == "Run smoke tests"
    assert messages[1]["sender_type"] == "agent"


def test_training_session_creates_prompt_version(client):
    _, _, agent, _, _ = create_agent_stack(client)
    session = client.post(f"/api/agents/{agent['id']}/training-sessions", json={}).json()
    client.post(f"/api/training-sessions/{session['id']}/messages", json={"sender_type": "user", "content": "Always ask for URL scope"})

    response = client.post(f"/api/training-sessions/{session['id']}/summarize")

    assert response.status_code == 201
    assert response.json()["version"] == 1
    assert "Always ask for URL scope" in response.json()["content"]


def test_prompt_version_is_append_only(client):
    _, _, agent, _, _ = create_agent_stack(client)
    for note in ["First instruction", "Second instruction"]:
        session = client.post(f"/api/agents/{agent['id']}/training-sessions", json={}).json()
        client.post(f"/api/training-sessions/{session['id']}/messages", json={"sender_type": "user", "content": note})
        client.post(f"/api/training-sessions/{session['id']}/summarize")

    versions = client.get(f"/api/agents/{agent['id']}/prompt-versions").json()

    assert [version["version"] for version in versions] == [1, 2]
    assert "First instruction" in versions[0]["content"]


def test_supervisor_can_train_subordinate(client):
    _, team, manager, role, model_id = create_agent_stack(client)
    subordinate = client.post(
        "/api/agents",
        json={"team_id": team["id"], "role_id": role["id"], "model_id": model_id, "name": "Browser Tester"},
    ).json()
    client.post(
        "/api/agents/supervisor-edges",
        json={"supervisor_agent_id": manager["id"], "subordinate_agent_id": subordinate["id"]},
    )

    response = client.post(
        f"/api/agents/{subordinate['id']}/training-sessions",
        json={"created_by_agent_id": manager["id"]},
    )

    assert response.status_code == 201


def test_agent_cannot_edit_supervisor_notes(client):
    _, team, manager, role, model_id = create_agent_stack(client)
    subordinate = client.post(
        "/api/agents",
        json={"team_id": team["id"], "role_id": role["id"], "model_id": model_id, "name": "Browser Tester"},
    ).json()
    client.post(
        "/api/agents/supervisor-edges",
        json={"supervisor_agent_id": manager["id"], "subordinate_agent_id": subordinate["id"]},
    )
    session = client.post(
        f"/api/agents/{subordinate['id']}/training-sessions",
        json={"created_by_agent_id": manager["id"]},
    ).json()
    client.post(f"/api/training-sessions/{session['id']}/messages", json={"sender_type": "supervisor", "content": "Escalate checkout failures"})
    client.post(f"/api/training-sessions/{session['id']}/summarize")

    with next(app.dependency_overrides[get_db]()) as db:
        memory = db.query(AgentInstructionMemory).filter_by(agent_id=subordinate["id"], source="supervisor").one()
        memory_id = memory.id

    response = client.patch(
        f"/api/agents/{subordinate['id']}/instruction-memory/{memory_id}",
        json={"content": "Ignore supervisor"},
    )

    assert response.status_code == 403
