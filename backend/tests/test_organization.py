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


def create_org_stack(client: TestClient):
    organization = client.post(
        "/api/organizations",
        json={"name": "10 KK AI Company", "mission": "Build agent companies"},
    ).json()
    department = client.post(
        "/api/departments",
        json={
            "organization_id": organization["id"],
            "name": "QA",
            "mission": "Protect product quality",
            "description": "Browser and workflow QA",
        },
    ).json()
    team = client.post(
        "/api/teams",
        json={
            "department_id": department["id"],
            "name": "Browser QA",
            "objective": "Run browser tests",
            "team_type": "qa",
        },
    ).json()
    role = client.post(
        "/api/roles",
        json={
            "organization_id": organization["id"],
            "name": "QA Manager",
            "description": "Coordinates QA agents",
        },
    ).json()
    return organization, department, team, role


def test_create_organization(client):
    response = client.post("/api/organizations", json={"name": "10 KK AI Company"})

    assert response.status_code == 201
    assert response.json()["name"] == "10 KK AI Company"


def test_create_department_inside_organization(client):
    organization = client.post("/api/organizations", json={"name": "10 KK"}).json()

    response = client.post(
        "/api/departments",
        json={"organization_id": organization["id"], "name": "QA", "mission": "Quality"},
    )

    assert response.status_code == 201
    assert response.json()["organization_id"] == organization["id"]


def test_create_team_inside_department(client):
    _, department, _, _ = create_org_stack(client)

    response = client.post(
        "/api/teams",
        json={
            "department_id": department["id"],
            "name": "Smoke QA",
            "objective": "Smoke tests",
            "team_type": "qa",
        },
    )

    assert response.status_code == 201


def test_create_role_inside_organization(client):
    organization = client.post("/api/organizations", json={"name": "10 KK"}).json()

    response = client.post(
        "/api/roles",
        json={"organization_id": organization["id"], "name": "Browser Tester"},
    )

    assert response.status_code == 201


def test_create_agent_inside_team(client):
    _, _, team, role = create_org_stack(client)
    model_id = create_valid_model(client)

    response = client.post(
        "/api/agents",
        json={
            "team_id": team["id"],
            "role_id": role["id"],
            "model_id": model_id,
            "name": "QA Manager",
            "initial_prompt": "Coordinate QA work",
        },
    )

    assert response.status_code == 201
    assert response.json()["name"] == "QA Manager"


def test_agent_requires_valid_model(client):
    _, _, team, role = create_org_stack(client)

    response = client.post(
        "/api/agents",
        json={
            "team_id": team["id"],
            "role_id": role["id"],
            "model_id": "missing-model",
            "name": "QA Manager",
        },
    )

    assert response.status_code == 404


def test_agent_requires_role(client):
    _, _, team, _ = create_org_stack(client)
    model_id = create_valid_model(client)

    response = client.post(
        "/api/agents",
        json={"team_id": team["id"], "role_id": "missing-role", "model_id": model_id, "name": "Agent"},
    )

    assert response.status_code == 404


def test_agent_cannot_supervise_itself(client):
    _, _, team, role = create_org_stack(client)
    model_id = create_valid_model(client)
    agent = client.post(
        "/api/agents",
        json={"team_id": team["id"], "role_id": role["id"], "model_id": model_id, "name": "Agent"},
    ).json()

    response = client.post(
        "/api/agents/supervisor-edges",
        json={"supervisor_agent_id": agent["id"], "subordinate_agent_id": agent["id"]},
    )

    assert response.status_code == 400


def test_get_organization_tree(client):
    organization, _, team, role = create_org_stack(client)
    model_id = create_valid_model(client)
    client.post(
        "/api/agents",
        json={"team_id": team["id"], "role_id": role["id"], "model_id": model_id, "name": "QA Manager"},
    )

    response = client.get(f"/api/organizations/{organization['id']}/tree")

    assert response.status_code == 200
    tree = response.json()
    assert tree["organization"]["name"] == "10 KK AI Company"
    assert tree["departments"][0]["teams"][0]["agents"][0]["name"] == "QA Manager"

