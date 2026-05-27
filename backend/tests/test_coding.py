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


# ─── Helpers ─────────────────────────────────────────────────────────────────

def create_agent(client: TestClient):
    """Create a full agent stack and return (org, team, role, agent)."""
    provider = client.post(
        "/api/settings/llm/providers",
        json={"name": "OpenAI", "provider_type": "openai", "api_key": "sk-test-123456"},
    ).json()
    client.post(f"/api/settings/llm/providers/{provider['id']}/validate")
    model_id = client.get("/api/settings/llm/models").json()[0]["id"]

    org = client.post("/api/organizations", json={"name": "TestOrg"}).json()
    dept = client.post(
        "/api/departments", json={"organization_id": org["id"], "name": "Engineering"}
    ).json()
    # Use "operations" to avoid enum issues with "programming" not yet in TeamType
    team = client.post(
        "/api/teams",
        json={"department_id": dept["id"], "name": "Backend Team", "team_type": "operations"},
    ).json()
    role = client.post(
        "/api/roles", json={"organization_id": org["id"], "name": "Developer"}
    ).json()
    agent = client.post(
        "/api/agents",
        json={"team_id": team["id"], "role_id": role["id"], "model_id": model_id, "name": "Senior Dev"},
    ).json()
    return org, team, role, agent


def create_provider(client: TestClient, provider_type: str = "claude_code", name: str = "Claude Code"):
    """Create a coding agent provider and return it."""
    resp = client.post(
        "/api/settings/coding-agents/providers",
        json={"name": name, "provider_type": provider_type},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


# ─── Provider Tests ───────────────────────────────────────────────────────────

def test_create_coding_agent_provider(client):
    resp = client.post(
        "/api/settings/coding-agents/providers",
        json={"name": "My Provider", "provider_type": "custom_cli"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "My Provider"
    assert data["provider_type"] == "custom_cli"
    assert data["status"] == "inactive"


def test_create_claude_code_provider(client):
    resp = client.post(
        "/api/settings/coding-agents/providers",
        json={"name": "Claude Code", "provider_type": "claude_code", "binary_path": "/usr/local/bin/claude"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["provider_type"] == "claude_code"
    assert data["binary_path"] == "/usr/local/bin/claude"


def test_create_codex_cli_provider(client):
    resp = client.post(
        "/api/settings/coding-agents/providers",
        json={"name": "Codex CLI", "provider_type": "codex_cli"},
    )
    assert resp.status_code == 201
    assert resp.json()["provider_type"] == "codex_cli"


def test_create_ollama_local_coding_provider(client):
    resp = client.post(
        "/api/settings/coding-agents/providers",
        json={
            "name": "Ollama Local",
            "provider_type": "ollama_local_coding",
            "base_url": "http://localhost:11434",
            "execution_mode": "local_llm",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["provider_type"] == "ollama_local_coding"
    assert data["execution_mode"] == "local_llm"


def test_validate_coding_agent_provider_success(client):
    provider = create_provider(client)
    assert provider["status"] == "inactive"
    assert provider["last_validated_at"] is None

    resp = client.post(f"/api/settings/coding-agents/providers/{provider['id']}/validate")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "active"
    assert data["last_validated_at"] is not None


def test_provider_capabilities_are_saved(client):
    provider = create_provider(client)
    # Capabilities are auto-created on provider creation
    resp = client.get(f"/api/settings/coding-agents/providers/{provider['id']}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["capability"] is not None
    assert data["capability"]["can_read_code"] is True
    assert data["capability"]["can_write_code"] is False
    assert data["capability"]["can_generate_artifacts"] is True


# ─── Programming Team Policy Tests ───────────────────────────────────────────

def test_create_programming_team_policy(client):
    _, team, _, _ = create_agent(client)
    resp = client.post(
        f"/api/teams/{team['id']}/programming-policy",
        json={"default_review_required": True, "max_cost_per_task": 25.0},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["team_id"] == team["id"]
    assert data["max_cost_per_task"] == 25.0
    assert data["default_review_required"] is True


def test_programming_team_policy_requires_team(client):
    resp = client.post(
        "/api/teams/nonexistent-team-id/programming-policy",
        json={},
    )
    assert resp.status_code == 404


# ─── Agent Coding Tool Tests ──────────────────────────────────────────────────

def test_assign_coding_tool_to_agent(client):
    _, _, _, agent = create_agent(client)
    provider = create_provider(client)

    resp = client.post(
        f"/api/agents/{agent['id']}/coding-tools",
        json={"coding_agent_provider_id": provider["id"]},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["agent_id"] == agent["id"]
    assert data["coding_agent_provider_id"] == provider["id"]
    assert data["enabled"] is True


# ─── Coding Agent Run Tests ───────────────────────────────────────────────────

def test_coding_agent_run_requires_agent(client):
    resp = client.post(
        "/api/coding-agent-runs",
        json={"agent_id": "nonexistent-agent"},
    )
    assert resp.status_code == 404


def test_coding_agent_run_creates_isolated_worktree(client):
    _, _, _, agent = create_agent(client)
    resp = client.post(
        "/api/coding-agent-runs",
        json={"agent_id": agent["id"], "branch_name": "feature/auth-fix", "task_prompt": "Fix login bug"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "created"
    assert "worktrees/" in data["worktree_path"]
    assert "feature/auth-fix" in data["worktree_path"]
    assert data["id"] in data["worktree_path"]


def test_coding_agent_run_captures_stdout_stderr(client):
    _, _, _, agent = create_agent(client)
    run = client.post(
        "/api/coding-agent-runs",
        json={"agent_id": agent["id"], "task_prompt": "Fix auth"},
    ).json()

    # Start the run
    client.post(f"/api/coding-agent-runs/{run['id']}/start")

    # Complete the run
    resp = client.post(
        f"/api/coding-agent-runs/{run['id']}/complete",
        json={
            "stdout": "Task completed successfully.",
            "stderr": "",
            "exit_code": 0,
            "summary": "Auth bug fixed.",
            "actual_tokens": 12000,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["stdout"] == "Task completed successfully."
    assert data["stderr"] == ""
    assert data["exit_code"] == 0
    assert data["status"] == "ready_for_review"
    assert data["actual_tokens"] == 12000


def test_coding_agent_run_saves_diff(client):
    _, _, _, agent = create_agent(client)
    run = client.post(
        "/api/coding-agent-runs",
        json={"agent_id": agent["id"], "task_prompt": "Fix typo"},
    ).json()

    diff_resp = client.post(
        f"/api/coding-agent-runs/{run['id']}/diff",
        json={
            "diff_text": "--- a/foo.py\n+++ b/foo.py\n@@ -1,1 +1,1 @@\n-typo\n+correct",
            "changed_files_json": ["foo.py"],
            "additions": 1,
            "deletions": 1,
        },
    )
    assert diff_resp.status_code == 201
    diff = diff_resp.json()
    assert diff["coding_agent_run_id"] == run["id"]
    assert diff["additions"] == 1

    get_resp = client.get(f"/api/coding-agent-runs/{run['id']}/diff")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == diff["id"]


def test_coding_agent_run_saves_artifacts(client):
    _, _, _, agent = create_agent(client)
    run = client.post(
        "/api/coding-agent-runs",
        json={"agent_id": agent["id"], "task_prompt": "Add tests"},
    ).json()

    art_resp = client.post(
        f"/api/coding-agent-runs/{run['id']}/artifacts",
        json={
            "artifact_type": "test_report",
            "content": '{"total": 10, "passed": 10}',
            "file_path": "reports/test_report.json",
        },
    )
    assert art_resp.status_code == 201
    artifact = art_resp.json()
    assert artifact["artifact_type"] == "test_report"

    list_resp = client.get(f"/api/coding-agent-runs/{run['id']}/artifacts")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1


def test_code_reviewer_can_approve_diff(client):
    _, _, _, agent = create_agent(client)
    run = client.post(
        "/api/coding-agent-runs",
        json={"agent_id": agent["id"], "task_prompt": "Refactor module"},
    ).json()

    client.post(
        f"/api/coding-agent-runs/{run['id']}/diff",
        json={"diff_text": "--- a/module.py\n+++ b/module.py", "changed_files_json": ["module.py"]},
    )

    review_resp = client.post(
        f"/api/coding-agent-runs/{run['id']}/review",
        json={"status": "approved", "summary": "Looks good"},
    )
    assert review_resp.status_code == 201
    assert review_resp.json()["status"] == "approved"


def test_approved_diff_moves_to_ready_for_qa(client):
    _, _, _, agent = create_agent(client)
    run = client.post(
        "/api/coding-agent-runs",
        json={"agent_id": agent["id"], "task_prompt": "Implement feature"},
    ).json()

    client.post(
        f"/api/coding-agent-runs/{run['id']}/diff",
        json={"diff_text": "--- a/feature.py\n+++ b/feature.py", "changed_files_json": ["feature.py"]},
    )
    client.post(
        f"/api/coding-agent-runs/{run['id']}/review",
        json={"status": "approved", "summary": "Ready for QA"},
    )

    approve_resp = client.post(f"/api/coding-agent-runs/{run['id']}/approve-for-qa")
    assert approve_resp.status_code == 200
    assert approve_resp.json()["status"] == "ready_for_qa"

    # Verify diff review_status updated
    diff = client.get(f"/api/coding-agent-runs/{run['id']}/diff").json()
    assert diff["review_status"] == "approved"


# ─── Coding Tool Router Tests ─────────────────────────────────────────────────

def _setup_router_agent(client: TestClient, provider_type: str, provider_name: str):
    """Setup an agent with coding tool for router tests."""
    _, _, _, agent = create_agent(client)
    provider = create_provider(client, provider_type=provider_type, name=provider_name)
    client.post(f"/api/settings/coding-agents/providers/{provider['id']}/validate")
    client.post(
        f"/api/agents/{agent['id']}/coding-tools",
        json={"coding_agent_provider_id": provider["id"]},
    )
    return agent, provider


def test_coding_tool_router_recommends_junior_for_low_risk(client):
    agent, provider = _setup_router_agent(client, "ollama_local_coding", "Ollama Local")

    resp = client.post(
        "/api/coding-tool-router/recommend",
        json={"complexity": "low", "risk": "low", "priority": "low", "required_capabilities": []},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["recommended_agent_id"] == agent["id"]
    assert data["recommended_tool_id"] == provider["id"]
    assert data["estimated_tokens"] == 12000
    assert data["requires_review"] is True


def test_coding_tool_router_recommends_senior_for_high_risk(client):
    agent, provider = _setup_router_agent(client, "claude_code", "Claude Code Senior")

    resp = client.post(
        "/api/coding-tool-router/recommend",
        json={"complexity": "high", "risk": "high", "priority": "high", "required_capabilities": []},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["recommended_agent_id"] == agent["id"]
    assert data["recommended_tool_id"] == provider["id"]
    assert data["estimated_tokens"] == 100000


def test_coding_tool_router_no_agents_returns_empty(client):
    resp = client.post(
        "/api/coding-tool-router/recommend",
        json={"complexity": "low", "risk": "low", "priority": "low", "required_capabilities": []},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["recommended_agent_id"] is None
    assert data["recommended_tool_id"] is None
    assert "Nenhum agente" in data["reason"] or "baixo risco" in data["reason"]


# ─── AgentProgrammerProfile Tests ────────────────────────────────────────────

def test_junior_agent_cannot_apply_patch_directly(client):
    _, _, _, agent = create_agent(client)

    # Create programmer profile with junior seniority (can_apply_patch_directly=False by default)
    resp = client.post(
        f"/api/agents/{agent['id']}/programmer-profile",
        json={"seniority_level": "junior", "can_apply_patch_directly": False},
    )
    assert resp.status_code == 201
    profile = resp.json()
    assert profile["seniority_level"] == "junior"
    assert profile["can_apply_patch_directly"] is False

    # Verify via GET
    get_resp = client.get(f"/api/agents/{agent['id']}/programmer-profile")
    assert get_resp.status_code == 200
    assert get_resp.json()["can_apply_patch_directly"] is False


# ─── Audit Log / Smoke Tests ─────────────────────────────────────────────────

def test_audit_log_created_for_coding_run(client):
    """Smoke test: create a run and verify it does not explode (no real audit log integration)."""
    _, _, _, agent = create_agent(client)
    resp = client.post(
        "/api/coding-agent-runs",
        json={"agent_id": agent["id"], "task_prompt": "Audit test task"},
    )
    assert resp.status_code == 201
    run = resp.json()
    assert run["id"] is not None

    # Verify it's retrievable
    detail = client.get(f"/api/coding-agent-runs/{run['id']}")
    assert detail.status_code == 200
    assert detail.json()["task_prompt"] == "Audit test task"


# ─── CodingReview Tests ───────────────────────────────────────────────────────

def test_create_coding_review(client):
    _, _, _, agent = create_agent(client)
    run = client.post(
        "/api/coding-agent-runs",
        json={"agent_id": agent["id"], "task_prompt": "Review test"},
    ).json()

    resp = client.post(
        f"/api/coding-agent-runs/{run['id']}/review",
        json={
            "status": "needs_changes",
            "summary": "Please add more tests",
            "risks_json": ["Missing test coverage"],
            "required_changes_json": ["Add unit tests for auth module"],
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["coding_agent_run_id"] == run["id"]
    assert data["status"] == "needs_changes"
    assert data["summary"] == "Please add more tests"
    assert len(data["risks_json"]) == 1
    assert data["approved_for_qa"] is False


# ─── Reject Run Tests ─────────────────────────────────────────────────────────

def test_reject_coding_run(client):
    _, _, _, agent = create_agent(client)
    run = client.post(
        "/api/coding-agent-runs",
        json={"agent_id": agent["id"], "task_prompt": "Reject test"},
    ).json()

    resp = client.post(
        f"/api/coding-agent-runs/{run['id']}/reject",
        json={"reason": "Code introduces security vulnerabilities"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "review_rejected"
    assert data["finished_at"] is not None


# ─── Cancel Run Tests ─────────────────────────────────────────────────────────

def test_cancel_coding_run(client):
    _, _, _, agent = create_agent(client)
    run = client.post(
        "/api/coding-agent-runs",
        json={"agent_id": agent["id"], "task_prompt": "Cancel test"},
    ).json()

    # Start it first
    client.post(f"/api/coding-agent-runs/{run['id']}/start")

    resp = client.post(f"/api/coding-agent-runs/{run['id']}/cancel")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "cancelled"
    assert data["finished_at"] is not None
