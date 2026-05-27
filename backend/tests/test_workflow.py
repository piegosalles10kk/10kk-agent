import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.workflow.engine import CanvasExecutor, GraphValidator
from app.workflow.models import WorkflowRun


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
    department = client.post("/api/departments", json={"organization_id": organization["id"], "name": "QA"}).json()
    team = client.post("/api/teams", json={"department_id": department["id"], "name": "Browser QA", "team_type": "qa"}).json()
    role = client.post("/api/roles", json={"organization_id": organization["id"], "name": "QA Manager"}).json()
    model_id = create_valid_model(client)
    agent = client.post(
        "/api/agents",
        json={"team_id": team["id"], "role_id": role["id"], "model_id": model_id, "name": "QA Manager"},
    ).json()
    return organization, agent


def create_graph_version(client: TestClient):
    organization, agent = create_agent_stack(client)
    graph = client.post("/api/graphs", json={"name": "Smoke Test", "organization_id": organization["id"]}).json()
    snapshot = {
        "nodes": [
            {"id": "input-1", "type": "input", "data": {"prompt": "Start"}},
            {"id": "agent-1", "type": "agent", "data": {"agent_id": agent["id"], "prompt": "Run smoke test"}},
            {"id": "output-1", "type": "output", "data": {}},
        ],
        "edges": [
            {"id": "edge-1", "source": "input-1", "target": "agent-1"},
            {"id": "edge-2", "source": "agent-1", "target": "output-1"},
        ],
    }
    version = client.post(f"/api/graphs/{graph['id']}/versions", json={"snapshot": snapshot}).json()
    return graph, version, agent


# ── existing tests (backward compatible) ──────────────────────────────

def test_create_graph(client):
    organization, _ = create_agent_stack(client)

    response = client.post("/api/graphs", json={"name": "Checkout QA", "organization_id": organization["id"]})

    assert response.status_code == 201
    assert response.json()["name"] == "Checkout QA"


def test_create_graph_version(client):
    graph, version, _ = create_graph_version(client)

    assert version["graph_id"] == graph["id"]
    assert version["version"] == 1
    assert len(version["snapshot"]["nodes"]) == 3


def test_workflow_run_requires_graph_version(client):
    response = client.post("/api/workflow-runs", json={"graph_version_id": "missing"})

    assert response.status_code == 404


def test_agent_run_status_transitions(client):
    _, version, _ = create_graph_version(client)

    run = client.post("/api/workflow-runs", json={"graph_version_id": version["id"]}).json()
    detail = client.get(f"/api/workflow-runs/{run['id']}").json()

    assert run["status"] == "completed"
    assert detail["agent_runs"][0]["status"] == "completed"


def test_execution_event_append_only(client):
    _, version, _ = create_graph_version(client)

    run = client.post("/api/workflow-runs", json={"graph_version_id": version["id"]}).json()
    detail = client.get(f"/api/workflow-runs/{run['id']}").json()

    event_types = [event["event_type"] for event in detail["execution_events"]]
    assert "workflow_started" in event_types
    assert "agent_completed" in event_types
    assert "workflow_completed" in event_types


def test_execute_single_agent_workflow(client):
    _, version, _ = create_graph_version(client)

    response = client.post("/api/workflow-runs", json={"graph_version_id": version["id"]})

    assert response.status_code == 201
    result = response.json()["result"]
    assert len(result) > 0


def test_graph_version_snapshot_does_not_change_after_edit(client):
    graph, first_version, _ = create_graph_version(client)
    client.post(
        f"/api/graphs/{graph['id']}/versions",
        json={"snapshot": {"nodes": [{"id": "input-2", "type": "input", "data": {}}], "edges": []}},
    )

    run = client.post("/api/workflow-runs", json={"graph_version_id": first_version["id"]}).json()
    detail = client.get(f"/api/workflow-runs/{run['id']}").json()

    assert detail["agent_runs"][0]["input"] == "Run smoke test"


def test_graph_update_endpoint(client):
    organization, _ = create_agent_stack(client)
    graph = client.post("/api/graphs", json={"name": "Original", "organization_id": organization["id"]}).json()

    response = client.patch(f"/api/graphs/{graph['id']}", json={"name": "Updated"})

    assert response.status_code == 200
    assert response.json()["name"] == "Updated"


# ── new tests ────────────────────────────────────────────────────────

def test_graph_validation_cycles(client):
    organization, _ = create_agent_stack(client)
    graph = client.post("/api/graphs", json={"name": "Cycle Graph", "organization_id": organization["id"]}).json()

    snapshot = {
        "nodes": [
            {"id": "a", "type": "start", "data": {}},
            {"id": "b", "type": "agent", "data": {}},
            {"id": "c", "type": "end", "data": {}},
        ],
        "edges": [
            {"id": "e1", "source": "a", "target": "b"},
            {"id": "e2", "source": "b", "target": "c"},
            {"id": "e3", "source": "c", "target": "a"},
        ],
    }
    client.post(f"/api/graphs/{graph['id']}/versions", json={"snapshot": snapshot})

    response = client.post(f"/api/graphs/{graph['id']}/validate")

    assert response.status_code == 200
    data = response.json()
    assert data["is_valid"] is False
    assert data["has_cycles"] is True
    assert len(data["errors"]) > 0


def test_graph_validation_orphans(client):
    organization, _ = create_agent_stack(client)
    graph = client.post("/api/graphs", json={"name": "Orphan Graph", "organization_id": organization["id"]}).json()

    snapshot = {
        "nodes": [
            {"id": "start", "type": "start", "data": {}},
            {"id": "end", "type": "end", "data": {}},
            {"id": "orphan", "type": "agent", "data": {}},
        ],
        "edges": [
            {"id": "e1", "source": "start", "target": "end"},
        ],
    }
    client.post(f"/api/graphs/{graph['id']}/versions", json={"snapshot": snapshot})

    response = client.post(f"/api/graphs/{graph['id']}/validate")

    assert response.status_code == 200
    data = response.json()
    assert len(data["orphan_nodes"]) > 0


def test_graph_validation_valid(client):
    organization, _ = create_agent_stack(client)
    graph = client.post("/api/graphs", json={"name": "Valid Graph", "organization_id": organization["id"]}).json()

    snapshot = {
        "nodes": [
            {"id": "start", "type": "start", "data": {}},
            {"id": "agent", "type": "agent", "data": {}},
            {"id": "end", "type": "end", "data": {}},
        ],
        "edges": [
            {"id": "e1", "source": "start", "target": "agent"},
            {"id": "e2", "source": "agent", "target": "end"},
        ],
    }
    client.post(f"/api/graphs/{graph['id']}/versions", json={"snapshot": snapshot})

    response = client.post(f"/api/graphs/{graph['id']}/validate")

    assert response.status_code == 200
    data = response.json()
    assert data["is_valid"] is True
    assert data["has_start_node"] is True
    assert data["has_end_node"] is True


def test_graph_version_increment(client):
    organization, _ = create_agent_stack(client)
    graph = client.post("/api/graphs", json={"name": "Version Graph", "organization_id": organization["id"]}).json()

    for i in range(3):
        client.post(
            f"/api/graphs/{graph['id']}/versions",
            json={"snapshot": {"nodes": [{"id": f"n-{i}", "type": "start", "data": {}}], "edges": []}},
        )

    versions = client.get(f"/api/graphs/{graph['id']}/versions").json()

    assert len(versions) == 3
    version_numbers = {v["version"] for v in versions}
    assert version_numbers == {1, 2, 3}


def test_engine_traversal_order(client):
    organization, _ = create_agent_stack(client)
    graph = client.post("/api/graphs", json={"name": "Traversal Graph", "organization_id": organization["id"]}).json()

    snapshot = {
        "nodes": [
            {"id": "start", "type": "start", "data": {"value": "first"}},
            {"id": "mid", "type": "action", "data": {"tool_name": "test", "prompt": "mid-node"}},
            {"id": "end", "type": "end", "data": {}},
        ],
        "edges": [
            {"id": "e1", "source": "start", "target": "mid"},
            {"id": "e2", "source": "mid", "target": "end"},
        ],
    }
    version = client.post(f"/api/graphs/{graph['id']}/versions", json={"snapshot": snapshot}).json()

    run = client.post("/api/workflow-runs", json={"graph_version_id": version["id"]}).json()

    assert run["status"] == "completed"
    assert len(run["result"]) > 0


def test_engine_conditional_branch(client):
    organization, _ = create_agent_stack(client)
    graph = client.post("/api/graphs", json={"name": "Conditional Graph", "organization_id": organization["id"]}).json()

    snapshot = {
        "nodes": [
            {"id": "start", "type": "start", "data": {"value": "success"}},
            {"id": "decide", "type": "decision", "data": {}},
            {"id": "path-a", "type": "action", "data": {"tool_name": "path_a", "prompt": "path A"}},
            {"id": "path-b", "type": "action", "data": {"tool_name": "path_b", "prompt": "path B"}},
            {"id": "end", "type": "end", "data": {}},
        ],
        "edges": [
            {"id": "e1", "source": "start", "target": "decide"},
            {"id": "e2", "source": "decide", "target": "path-a", "condition": {"path": "start", "op": "eq", "value": "success"}},
            {"id": "e3", "source": "decide", "target": "path-b", "condition": {"path": "start", "op": "eq", "value": "failure"}},
            {"id": "e4", "source": "path-a", "target": "end"},
            {"id": "e5", "source": "path-b", "target": "end"},
        ],
    }
    version = client.post(f"/api/graphs/{graph['id']}/versions", json={"snapshot": snapshot}).json()

    run = client.post("/api/workflow-runs", json={"graph_version_id": version["id"]}).json()

    assert run["status"] == "completed"

    detail = client.get(f"/api/workflow-runs/{run['id']}").json()
    tool_names = [tc["tool_name"] for tc in detail["tool_calls"]]
    assert "path_a" in tool_names
    assert "path_b" not in tool_names


def test_engine_execute_partial(client):
    organization, agent = create_agent_stack(client)
    graph = client.post("/api/graphs", json={"name": "Partial Graph", "organization_id": organization["id"]}).json()

    snapshot = {
        "nodes": [
            {"id": "start", "type": "start", "data": {"value": "begin"}},
            {"id": "mid", "type": "agent", "data": {"agent_id": agent["id"], "prompt": "middle node"}},
            {"id": "end", "type": "end", "data": {}},
        ],
        "edges": [
            {"id": "e1", "source": "start", "target": "mid"},
            {"id": "e2", "source": "mid", "target": "end"},
        ],
    }
    version = client.post(f"/api/graphs/{graph['id']}/versions", json={"snapshot": snapshot}).json()

    run = client.post("/api/workflow-runs", json={"graph_version_id": version["id"]}).json()

    partial = client.post(f"/api/workflow-runs/{run['id']}/execute-node/mid").json()
    assert partial["status"] == "completed"

    detail = client.get(f"/api/workflow-runs/{run['id']}").json()
    assert len(detail["agent_runs"]) >= 1


def test_canvas_sync(client):
    organization, _ = create_agent_stack(client)
    graph = client.post("/api/graphs", json={"name": "Sync Graph", "organization_id": organization["id"]}).json()

    # Initial version
    v1 = client.post(
        f"/api/graphs/{graph['id']}/versions",
        json={"snapshot": {"nodes": [{"id": "a", "type": "start", "data": {}}], "edges": []}},
    ).json()

    # Sync: add a node and an edge
    sync_payload = {
        "nodes": [
            {"id": "a", "type": "start", "data": {}, "operation": "create"},
            {"id": "b", "type": "end", "data": {}, "operation": "create"},
        ],
        "edges": [
            {"id": "e1", "source": "a", "target": "b", "operation": "create"},
        ],
        "etag": str(v1["version"]),
    }
    response = client.post(f"/api/graphs/{graph['id']}/sync", json=sync_payload)

    assert response.status_code == 201
    v2 = response.json()
    assert v2["version"] == 2
    assert len(v2["snapshot"]["nodes"]) == 2
    assert len(v2["snapshot"]["edges"]) == 1

    # Sync: delete node b
    sync_delete = {
        "nodes": [
            {"id": "b", "type": "end", "data": {}, "operation": "delete"},
        ],
        "edges": [],
    }
    response = client.post(f"/api/graphs/{graph['id']}/sync", json=sync_delete)
    assert response.status_code == 201
    v3 = response.json()
    assert v3["version"] == 3
    assert len(v3["snapshot"]["nodes"]) == 1


def test_canvas_sync_conflict(client):
    organization, _ = create_agent_stack(client)
    graph = client.post("/api/graphs", json={"name": "Conflict Graph", "organization_id": organization["id"]}).json()

    client.post(
        f"/api/graphs/{graph['id']}/versions",
        json={"snapshot": {"nodes": [{"id": "a", "type": "start", "data": {}}], "edges": []}},
    )

    response = client.post(
        f"/api/graphs/{graph['id']}/sync",
        json={
            "nodes": [{"id": "b", "type": "end", "data": {}, "operation": "create"}],
            "edges": [],
            "etag": "999",
        },
        headers={"If-Match": "999"},
    )

    assert response.status_code == 409


def test_engine_evaluate_condition():
    context = {"result": "success", "count": 5}

    assert CanvasExecutor._evaluate_condition({"path": "result", "op": "eq", "value": "success"}, context) is True
    assert CanvasExecutor._evaluate_condition({"path": "result", "op": "eq", "value": "failure"}, context) is False
    assert CanvasExecutor._evaluate_condition({"path": "result", "op": "neq", "value": "failure"}, context) is True
    assert CanvasExecutor._evaluate_condition({"path": "count", "op": "gt", "value": 3}, context) is True
    assert CanvasExecutor._evaluate_condition({"path": "count", "op": "lt", "value": 3}, context) is False
    assert CanvasExecutor._evaluate_condition({"path": "missing", "op": "exists"}, context) is False
    assert CanvasExecutor._evaluate_condition({"path": "result", "op": "exists"}, context) is True
    assert CanvasExecutor._evaluate_condition({"path": "result", "op": "contains", "value": "suc"}, context) is True
    assert CanvasExecutor._evaluate_condition(None, context) is True
    assert CanvasExecutor._evaluate_condition({}, context) is True


def test_graph_validator_no_start_warning():
    snapshot = {
        "nodes": [
            {"id": "a", "type": "agent", "data": {}},
            {"id": "b", "type": "end", "data": {}},
        ],
        "edges": [
            {"id": "e1", "source": "a", "target": "b"},
        ],
    }
    result = GraphValidator.validate_graph_structure(snapshot)
    assert result["is_valid"] is True
    assert len(result["warnings"]) > 0
    assert result["has_start_node"] is False
    assert result["has_end_node"] is True


def test_graph_validator_edge_unknown_source():
    snapshot = {
        "nodes": [
            {"id": "a", "type": "start", "data": {}},
        ],
        "edges": [
            {"id": "e1", "source": "unknown", "target": "a"},
        ],
    }
    result = GraphValidator.validate_graph_structure(snapshot)
    assert result["is_valid"] is False
    assert len(result["errors"]) > 0
