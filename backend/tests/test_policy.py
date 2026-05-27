import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, get_db

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_policy.db"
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

def make_policy(name="Default Policy", scope="system"):
    return client.post("/api/policies", json={"name": name, "scope": scope}).json()


def make_permission(name="read:agents"):
    return client.post(
        "/api/policies/permissions/create",
        json={"name": name, "resource_type": "agents", "action": "read"},
    ).json()


# --- Global Policies ---

def test_create_policy():
    resp = client.post("/api/policies", json={"name": "Token Limit Policy", "scope": "system"})
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Token Limit Policy"
    assert data["is_active"] is True


def test_list_policies():
    make_policy("P1")
    make_policy("P2")
    resp = client.get("/api/policies")
    assert resp.status_code == 200
    assert len(resp.json()) == 2


def test_get_policy():
    policy = make_policy()
    resp = client.get(f"/api/policies/{policy['id']}")
    assert resp.status_code == 200
    assert resp.json()["id"] == policy["id"]


def test_get_policy_not_found():
    resp = client.get("/api/policies/nonexistent")
    assert resp.status_code == 404


def test_toggle_policy():
    policy = make_policy()
    assert policy["is_active"] is True
    resp = client.patch(f"/api/policies/{policy['id']}/toggle")
    assert resp.status_code == 200
    assert resp.json()["is_active"] is False
    resp2 = client.patch(f"/api/policies/{policy['id']}/toggle")
    assert resp2.json()["is_active"] is True


# --- Policy Rules ---

def test_create_rule():
    policy = make_policy()
    resp = client.post(
        f"/api/policies/{policy['id']}/rules",
        json={"condition": {"action_type": "ssh_exec"}, "action": "require_approval", "priority": 10},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["action"] == "require_approval"
    assert data["policy_id"] == policy["id"]


def test_list_rules():
    policy = make_policy()
    client.post(f"/api/policies/{policy['id']}/rules", json={"condition": {}, "action": "deny", "priority": 1})
    client.post(f"/api/policies/{policy['id']}/rules", json={"condition": {}, "action": "allow", "priority": 5})
    resp = client.get(f"/api/policies/{policy['id']}/rules")
    assert resp.status_code == 200
    assert len(resp.json()) == 2
    # highest priority first
    assert resp.json()[0]["priority"] == 5


def test_rule_policy_not_found():
    resp = client.post("/api/policies/bad/rules", json={"condition": {}, "action": "deny"})
    assert resp.status_code == 404


# --- Policy Checks ---

def test_run_policy_check_allow():
    policy = make_policy()
    resp = client.post(
        f"/api/policies/{policy['id']}/check",
        json={"action_type": "read_file", "context": {}},
    )
    assert resp.status_code == 201
    assert resp.json()["result"] == "allow"


def test_run_policy_check_matches_rule():
    policy = make_policy()
    client.post(
        f"/api/policies/{policy['id']}/rules",
        json={"condition": {"action_type": "ssh_exec"}, "action": "deny", "priority": 10},
    )
    resp = client.post(
        f"/api/policies/{policy['id']}/check",
        json={"action_type": "ssh_exec", "context": {}},
    )
    assert resp.status_code == 201
    assert resp.json()["result"] == "deny"


def test_list_recent_checks():
    policy = make_policy()
    client.post(f"/api/policies/{policy['id']}/check", json={"action_type": "read_file", "context": {}})
    resp = client.get("/api/policies/checks/recent")
    assert resp.status_code == 200
    assert len(resp.json()) >= 1


# --- Permissions ---

def test_create_permission():
    resp = client.post(
        "/api/policies/permissions/create",
        json={"name": "write:files", "resource_type": "files", "action": "write"},
    )
    assert resp.status_code == 201
    assert resp.json()["name"] == "write:files"


def test_list_permissions():
    make_permission("read:files")
    make_permission("delete:files")
    resp = client.get("/api/policies/permissions/list")
    assert resp.status_code == 200
    assert len(resp.json()) == 2


# --- Agent Permissions ---

def test_grant_agent_permission():
    perm = make_permission()
    resp = client.post(
        "/api/policies/agent-permissions/grant",
        json={"agent_id": FAKE_AGENT_ID, "permission_id": perm["id"], "granted_by": "admin"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["agent_id"] == FAKE_AGENT_ID
    assert data["is_active"] is True


def test_grant_agent_permission_invalid_perm():
    resp = client.post(
        "/api/policies/agent-permissions/grant",
        json={"agent_id": FAKE_AGENT_ID, "permission_id": "nonexistent"},
    )
    assert resp.status_code == 404


def test_revoke_agent_permission():
    perm = make_permission()
    ap = client.post(
        "/api/policies/agent-permissions/grant",
        json={"agent_id": FAKE_AGENT_ID, "permission_id": perm["id"]},
    ).json()
    resp = client.patch(f"/api/policies/agent-permissions/{ap['id']}/revoke")
    assert resp.status_code == 200
    assert resp.json()["is_active"] is False


def test_list_agent_permissions_filtered():
    perm = make_permission()
    client.post(
        "/api/policies/agent-permissions/grant",
        json={"agent_id": FAKE_AGENT_ID, "permission_id": perm["id"]},
    )
    resp = client.get(f"/api/policies/agent-permissions/list?agent_id={FAKE_AGENT_ID}")
    assert resp.status_code == 200
    assert len(resp.json()) == 1


# --- Approval Policies ---

def test_create_approval_policy():
    resp = client.post(
        "/api/policies/approvals/create",
        json={
            "name": "SSH Approval",
            "trigger_condition": {"action_type": "ssh_exec"},
            "approvers": ["manager-001"],
            "min_approvals": 1,
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "SSH Approval"
    assert data["min_approvals"] == 1
    assert "manager-001" in data["approvers"]


def test_toggle_approval_policy():
    policy = client.post(
        "/api/policies/approvals/create",
        json={"name": "Destroy Approval", "approvers": ["admin"], "min_approvals": 2},
    ).json()
    assert policy["is_active"] is True
    resp = client.patch(f"/api/policies/approvals/{policy['id']}/toggle")
    assert resp.status_code == 200
    assert resp.json()["is_active"] is False


def test_list_approval_policies():
    client.post("/api/policies/approvals/create", json={"name": "AP1", "approvers": []})
    client.post("/api/policies/approvals/create", json={"name": "AP2", "approvers": []})
    resp = client.get("/api/policies/approvals/list")
    assert resp.status_code == 200
    assert len(resp.json()) == 2


# --- Sensitive Actions ---

def test_register_sensitive_action():
    resp = client.post(
        "/api/policies/sensitive-actions/register",
        json={"action_type": "drop_database", "description": "Drops a DB", "risk_level": "critical"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["action_type"] == "drop_database"
    assert data["risk_level"] == "critical"
    assert data["requires_approval"] is True


def test_sensitive_action_with_policy():
    policy = make_policy()
    resp = client.post(
        "/api/policies/sensitive-actions/register",
        json={"action_type": "rm_rf", "risk_level": "critical", "policy_id": policy["id"]},
    )
    assert resp.status_code == 201
    assert resp.json()["policy_id"] == policy["id"]


def test_sensitive_action_invalid_policy():
    resp = client.post(
        "/api/policies/sensitive-actions/register",
        json={"action_type": "nuke", "policy_id": "nonexistent"},
    )
    assert resp.status_code == 404


def test_list_sensitive_actions():
    client.post("/api/policies/sensitive-actions/register", json={"action_type": "exec_shell"})
    client.post("/api/policies/sensitive-actions/register", json={"action_type": "write_config"})
    resp = client.get("/api/policies/sensitive-actions/list")
    assert resp.status_code == 200
    assert len(resp.json()) == 2
