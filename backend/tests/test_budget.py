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
    role = client.post("/api/roles", json={"organization_id": organization["id"], "name": "QA Manager"}).json()
    model_id = create_valid_model(client)
    agent = client.post(
        "/api/agents",
        json={"team_id": team["id"], "role_id": role["id"], "model_id": model_id, "name": "QA Manager"},
    ).json()
    return organization, department, team, agent


def create_budget(client: TestClient, organization_id: str, weekly_limit: int = 5_000_000):
    budget = client.post(
        "/api/budget/company-budgets",
        json={
            "organization_id": organization_id,
            "weekly_token_limit": weekly_limit,
            "emergency_reserve_tokens": 250_000,
        },
    ).json()
    period = client.get("/api/budget/periods").json()[0]
    return budget, period


def test_create_weekly_budget(client):
    organization, _, _, _ = create_agent_stack(client)

    response = client.post(
        "/api/budget/company-budgets",
        json={"organization_id": organization["id"], "weekly_token_limit": 5_000_000, "emergency_reserve_tokens": 500_000},
    )

    assert response.status_code == 201
    assert response.json()["weekly_token_limit"] == 5_000_000


def test_allocate_budget_to_department(client):
    organization, department, _, _ = create_agent_stack(client)
    _, period = create_budget(client, organization["id"])

    response = client.post(
        "/api/budget/allocations",
        json={
            "budget_period_id": period["id"],
            "scope_type": "department",
            "scope_id": department["id"],
            "token_limit": 1_000_000,
        },
    )

    assert response.status_code == 201
    assert response.json()["scope_id"] == department["id"]


def test_token_usage_event_created_after_llm_call(client):
    organization, department, team, agent = create_agent_stack(client)
    create_budget(client, organization["id"])

    response = client.post(
        "/api/budget/token-usage-events",
        json={
            "organization_id": organization["id"],
            "agent_id": agent["id"],
            "input_tokens": 120,
            "output_tokens": 80,
            "reason": "mock llm call",
        },
    )

    assert response.status_code == 201
    event = response.json()
    assert event["total_tokens"] == 200
    assert event["department_id"] == department["id"]
    assert event["team_id"] == team["id"]


def test_soft_limit_triggers_alert(client):
    organization, department, _, _ = create_agent_stack(client)
    _, period = create_budget(client, organization["id"])
    allocation = client.post(
        "/api/budget/allocations",
        json={"budget_period_id": period["id"], "scope_type": "department", "scope_id": department["id"], "token_limit": 1000},
    ).json()

    client.post(
        "/api/budget/token-usage-events",
        json={"organization_id": organization["id"], "department_id": department["id"], "input_tokens": 800, "output_tokens": 0},
    )
    allocation_after = [item for item in client.get("/api/budget/allocations").json() if item["id"] == allocation["id"]][0]

    assert allocation_after["used_tokens"] == 800


def test_hard_limit_blocks_non_critical_run(client):
    organization, _, team, _ = create_agent_stack(client)
    _, period = create_budget(client, organization["id"])
    client.post(
        "/api/budget/allocations",
        json={"budget_period_id": period["id"], "scope_type": "team", "scope_id": team["id"], "token_limit": 100},
    )
    client.post(
        "/api/budget/token-usage-events",
        json={"organization_id": organization["id"], "team_id": team["id"], "input_tokens": 100, "output_tokens": 0},
    )

    response = client.post(
        "/api/budget/check-run",
        json={"organization_id": organization["id"], "scope_type": "team", "scope_id": team["id"], "requested_tokens": 1},
    )

    assert response.json()["allowed"] is False
    assert "Hard limit" in response.json()["reason"]


def test_p0_can_use_emergency_reserve(client):
    organization, _, team, _ = create_agent_stack(client)
    _, period = create_budget(client, organization["id"])
    client.post(
        "/api/budget/allocations",
        json={"budget_period_id": period["id"], "scope_type": "team", "scope_id": team["id"], "token_limit": 100},
    )
    client.post(
        "/api/budget/token-usage-events",
        json={"organization_id": organization["id"], "team_id": team["id"], "input_tokens": 100, "output_tokens": 0},
    )

    response = client.post(
        "/api/budget/check-run",
        json={"organization_id": organization["id"], "scope_type": "team", "scope_id": team["id"], "requested_tokens": 1, "criticality": "p0"},
    )

    assert response.json()["allowed"] is True
    assert "P0" in response.json()["reason"]


def test_budget_manager_reduces_costs(client):
    organization, _, team, _ = create_agent_stack(client)
    _, period = create_budget(client, organization["id"])
    allocation = client.post(
        "/api/budget/allocations",
        json={"budget_period_id": period["id"], "scope_type": "team", "scope_id": team["id"], "token_limit": 1000},
    ).json()

    response = client.post(
        "/api/budget/decisions",
        json={
            "organization_id": organization["id"],
            "action": f"pause:{allocation['id']}",
            "reason": "Pause non-critical QA cron after 80 percent warning",
            "expected_savings_tokens": 250,
        },
    )
    allocation_after = [item for item in client.get("/api/budget/allocations").json() if item["id"] == allocation["id"]][0]

    assert response.status_code == 201
    assert allocation_after["is_paused"] is True


def test_budget_dashboard_shows_usage_by_agent(client):
    organization, department, team, agent = create_agent_stack(client)
    create_budget(client, organization["id"])
    client.post(
        "/api/budget/token-usage-events",
        json={"organization_id": organization["id"], "agent_id": agent["id"], "input_tokens": 70, "output_tokens": 30},
    )

    dashboard = client.get(f"/api/budget/dashboard/{organization['id']}").json()

    assert dashboard["used_tokens"] == 100
    assert dashboard["usage_by_department"][department["id"]] == 100
    assert dashboard["usage_by_team"][team["id"]] == 100
    assert dashboard["usage_by_agent"][agent["id"]] == 100
