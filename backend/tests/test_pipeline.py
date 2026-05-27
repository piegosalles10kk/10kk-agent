import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.pipeline.models import PipelineStageType, SOFTWARE_PIPELINE_STAGES


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


# ── helpers ───────────────────────────────────────────────────────────────────

def _make_agent(client: TestClient):
    provider = client.post(
        "/api/settings/llm/providers",
        json={"name": "OpenAI", "provider_type": "openai", "api_key": "sk-test-pipeline"},
    ).json()
    client.post(f"/api/settings/llm/providers/{provider['id']}/validate")
    model_id = client.get("/api/settings/llm/models").json()[0]["id"]

    org = client.post("/api/organizations", json={"name": "DevCorp"}).json()
    dept = client.post("/api/departments", json={"organization_id": org["id"], "name": "Dev"}).json()
    team = client.post("/api/teams", json={"department_id": dept["id"], "name": "Backend", "team_type": "operations"}).json()
    role = client.post("/api/roles", json={"organization_id": org["id"], "name": "Developer"}).json()
    agent = client.post("/api/agents", json={"team_id": team["id"], "role_id": role["id"], "model_id": model_id, "name": "Dev 1"}).json()
    return team, agent


def _create_run(client, title="Calculadora HTML"):
    return client.post("/api/pipelines", json={
        "title": title,
        "description": "Projeto simples de calculadora",
        "pipeline_type": "software",
    })


# ── Creation ──────────────────────────────────────────────────────────────────

def test_create_software_pipeline_has_correct_stages(client):
    resp = _create_run(client)

    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "unassigned"  # default is now unassigned
    assert data["pipeline_type"] == "software"
    stages = data["stages"]
    assert len(stages) == len(SOFTWARE_PIPELINE_STAGES)
    stage_types = [s["stage_type"] for s in stages]
    for expected in SOFTWARE_PIPELINE_STAGES:
        assert expected.value in stage_types


def test_create_pipeline_all_stages_start_pending(client):
    run = _create_run(client).json()

    for stage in run["stages"]:
        assert stage["status"] == "pending"


def test_list_pipelines(client):
    _create_run(client, "Run A")
    _create_run(client, "Run B")

    resp = client.get("/api/pipelines")

    assert resp.status_code == 200
    assert len(resp.json()) == 2


def test_get_pipeline_not_found(client):
    resp = client.get("/api/pipelines/nonexistent")

    assert resp.status_code == 404


# ── Start ─────────────────────────────────────────────────────────────────────

def test_start_pipeline_activates_first_stage(client):
    run = _create_run(client).json()

    resp = client.post(f"/api/pipelines/{run['id']}/start")

    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "running"
    assert data["current_stage"] == PipelineStageType.architecture.value


def test_start_pipeline_twice_returns_400(client):
    run = _create_run(client).json()
    client.post(f"/api/pipelines/{run['id']}/start")

    resp = client.post(f"/api/pipelines/{run['id']}/start")

    assert resp.status_code == 400


# ── Advance ───────────────────────────────────────────────────────────────────

def test_advance_pipeline_moves_to_next_stage(client):
    run = _create_run(client).json()
    client.post(f"/api/pipelines/{run['id']}/start")

    resp = client.post(f"/api/pipelines/{run['id']}/advance", json={
        "result_summary": "Arquitetura definida: SPA HTML/CSS/JS",
        "approved": True,
    })

    assert resp.status_code == 200
    data = resp.json()
    assert data["current_stage"] == PipelineStageType.arch_review.value
    assert data["status"] == "running"


def test_advance_pipeline_accumulates_context(client):
    run = _create_run(client).json()
    client.post(f"/api/pipelines/{run['id']}/start")

    client.post(f"/api/pipelines/{run['id']}/advance", json={
        "result_summary": "Arquitetura: SPA simples",
        "approved": True,
    })
    run = client.get(f"/api/pipelines/{run['id']}").json()

    assert "Arquitetura: SPA simples" in run["accumulated_context"]


def test_advance_pipeline_through_all_stages_completes(client):
    run = _create_run(client).json()
    client.post(f"/api/pipelines/{run['id']}/start")

    for _ in SOFTWARE_PIPELINE_STAGES:
        resp = client.post(f"/api/pipelines/{run['id']}/advance", json={
            "result_summary": "OK",
            "approved": True,
        })

    assert resp.status_code == 200
    assert resp.json()["status"] == "completed"
    assert resp.json()["current_stage"] is None


def test_advance_pipeline_rejected_marks_failed(client):
    run = _create_run(client).json()
    client.post(f"/api/pipelines/{run['id']}/start")

    resp = client.post(f"/api/pipelines/{run['id']}/advance", json={
        "result_summary": "Arquitetura rejeitada",
        "approved": False,
    })

    assert resp.status_code == 200
    assert resp.json()["status"] == "failed"


def test_advance_pending_pipeline_returns_400(client):
    run = _create_run(client).json()

    resp = client.post(f"/api/pipelines/{run['id']}/advance", json={"approved": True})

    assert resp.status_code == 400


# ── Stages ────────────────────────────────────────────────────────────────────

def test_list_stages(client):
    run = _create_run(client).json()

    resp = client.get(f"/api/pipelines/{run['id']}/stages")

    assert resp.status_code == 200
    assert len(resp.json()) == len(SOFTWARE_PIPELINE_STAGES)


# ── Tasks ─────────────────────────────────────────────────────────────────────

def test_create_task_in_active_stage(client):
    run = _create_run(client).json()
    client.post(f"/api/pipelines/{run['id']}/start")
    active_stage = next(s for s in client.get(f"/api/pipelines/{run['id']}/stages").json() if s["status"] == "running")

    resp = client.post(f"/api/pipelines/{run['id']}/stages/{active_stage['id']}/tasks", json={
        "title": "Criar layout HTML",
        "description": "Estrutura básica da calculadora",
        "task_type": "feature",
    })

    assert resp.status_code == 201
    data = resp.json()
    assert data["title"] == "Criar layout HTML"
    assert data["status"] == "unassigned"  # default is now unassigned
    assert data["run_id"] == run["id"]


def test_claim_task(client):
    _, agent = _make_agent(client)
    run = _create_run(client).json()
    client.post(f"/api/pipelines/{run['id']}/start")
    active_stage = next(s for s in client.get(f"/api/pipelines/{run['id']}/stages").json() if s["status"] == "running")
    task = client.post(f"/api/pipelines/{run['id']}/stages/{active_stage['id']}/tasks", json={
        "title": "Implementar soma",
        "task_type": "feature",
    }).json()

    resp = client.post(f"/api/pipelines/tasks/{task['id']}/claim", json={"agent_id": agent["id"]})

    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "assigned"  # claim now assigns
    assert data["assigned_agent_id"] == agent["id"]


def test_claim_already_claimed_task_returns_400(client):
    _, agent = _make_agent(client)
    run = _create_run(client).json()
    client.post(f"/api/pipelines/{run['id']}/start")
    active_stage = next(s for s in client.get(f"/api/pipelines/{run['id']}/stages").json() if s["status"] == "running")
    task = client.post(f"/api/pipelines/{run['id']}/stages/{active_stage['id']}/tasks", json={
        "title": "Soma",
        "task_type": "feature",
    }).json()
    client.post(f"/api/pipelines/tasks/{task['id']}/claim", json={"agent_id": agent["id"]})

    resp = client.post(f"/api/pipelines/tasks/{task['id']}/claim", json={"agent_id": agent["id"]})

    assert resp.status_code == 400


def test_complete_task_success(client):
    _, agent = _make_agent(client)
    run = _create_run(client).json()
    client.post(f"/api/pipelines/{run['id']}/start")
    active_stage = next(s for s in client.get(f"/api/pipelines/{run['id']}/stages").json() if s["status"] == "running")
    task = client.post(f"/api/pipelines/{run['id']}/stages/{active_stage['id']}/tasks", json={
        "title": "Botao de divisao",
        "task_type": "feature",
    }).json()
    client.post(f"/api/pipelines/tasks/{task['id']}/claim", json={"agent_id": agent["id"]})

    resp = client.post(f"/api/pipelines/tasks/{task['id']}/complete", json={
        "output": "Botao implementado com operador /",
        "success": True,
    })

    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "completed"  # done renamed to completed
    assert data["output"] == "Botao implementado com operador /"
    assert data["completed_at"] is not None


def test_complete_task_failure(client):
    _, agent = _make_agent(client)
    run = _create_run(client).json()
    client.post(f"/api/pipelines/{run['id']}/start")
    active_stage = next(s for s in client.get(f"/api/pipelines/{run['id']}/stages").json() if s["status"] == "running")
    task = client.post(f"/api/pipelines/{run['id']}/stages/{active_stage['id']}/tasks", json={
        "title": "Divisao por zero",
        "task_type": "feature",
    }).json()
    client.post(f"/api/pipelines/tasks/{task['id']}/claim", json={"agent_id": agent["id"]})

    resp = client.post(f"/api/pipelines/tasks/{task['id']}/complete", json={
        "output": "Erro: divisao por zero nao tratada",
        "success": False,
    })

    assert resp.status_code == 200
    assert resp.json()["status"] == "failed"


def test_list_pending_tasks(client):
    run = _create_run(client).json()
    client.post(f"/api/pipelines/{run['id']}/start")
    active_stage = next(s for s in client.get(f"/api/pipelines/{run['id']}/stages").json() if s["status"] == "running")

    for i in range(3):
        client.post(f"/api/pipelines/{run['id']}/stages/{active_stage['id']}/tasks", json={
            "title": f"Task {i}",
            "task_type": "feature",
        })

    resp = client.get("/api/pipelines/tasks/pending")

    assert resp.status_code == 200
    assert len(resp.json()) == 3


def test_list_pending_tasks_filtered_by_team(client):
    team, _ = _make_agent(client)
    run = _create_run(client).json()
    client.post(f"/api/pipelines/{run['id']}/start")
    active_stage = next(s for s in client.get(f"/api/pipelines/{run['id']}/stages").json() if s["status"] == "running")

    client.post(f"/api/pipelines/{run['id']}/stages/{active_stage['id']}/tasks", json={
        "title": "Task do time",
        "assigned_team_id": team["id"],
    })
    client.post(f"/api/pipelines/{run['id']}/stages/{active_stage['id']}/tasks", json={
        "title": "Task sem time",
    })

    resp = client.get(f"/api/pipelines/tasks/pending?team_id={team['id']}")

    assert resp.status_code == 200
    assert len(resp.json()) == 1
    assert resp.json()[0]["title"] == "Task do time"


# ── Agent Context tests ────────────────────────────────────────────────────────

def test_build_agent_context_returns_non_empty(client):
    """build_agent_context must return non-empty string (platform context always included)."""
    from app.pipeline.agent_context import build_agent_context

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)
    db = Session()

    try:
        from app.organization.models import Agent, Department, Organization, Role, Team
        from app.llm.models import LLMProvider, LLMModel

        org = Organization(name="TestOrg")
        db.add(org)
        db.flush()

        dept = Department(name="Eng", organization_id=org.id)
        db.add(dept)
        db.flush()

        team = Team(name="Backend", department_id=dept.id, team_type="development")
        db.add(team)
        db.flush()

        role = Role(name="Developer", organization_id=org.id)
        db.add(role)
        db.flush()

        agent = Agent(name="DevBot", team_id=team.id, role_id=role.id)
        db.add(agent)
        db.flush()

        class _FakeTask:
            title = "Test task"
            description = "Test description"
            task_type = "feature"

        ctx = build_agent_context(db, _FakeTask(), agent)
        assert ctx, "build_agent_context should not return empty string"
        assert "10KK AI Company OS" in ctx, "Context should include platform description"
    finally:
        db.close()


def test_mcp_tools_appear_in_agent_context(client):
    """MCP tools listing must appear in agent context when tools exist."""
    from app.pipeline.agent_context import build_agent_context

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)
    db = Session()

    try:
        from app.organization.models import Agent, Department, Organization, Role, Team
        from app.mcp.models import MCPServer, MCPTool

        org = Organization(name="TestOrg")
        db.add(org)
        db.flush()

        dept = Department(name="Eng", organization_id=org.id)
        db.add(dept)
        db.flush()

        team = Team(name="Backend", department_id=dept.id, team_type="development")
        db.add(team)
        db.flush()

        role = Role(name="Developer", organization_id=org.id)
        db.add(role)
        db.flush()

        agent = Agent(name="DevBot", team_id=team.id, role_id=role.id)
        db.add(agent)
        db.flush()

        server = MCPServer(name="TestServer", command="echo", is_active=True)
        db.add(server)
        db.flush()

        tool = MCPTool(
            server_id=server.id,
            name="test_tool",
            description="A test MCP tool",
            is_active=True,
        )
        db.add(tool)
        db.commit()

        from app.pipeline.agent_context import get_mcp_tools_context
        ctx = get_mcp_tools_context(db)
        assert ctx, "MCP context should not be empty when tools exist"
        assert "TestServer" in ctx, "MCP context should list server name"
        assert "test_tool" in ctx, "MCP context should list tool name"
    finally:
        db.close()


def test_rag_results_appear_in_context(client):
    """RAG query results must appear in agent context when relevant chunks exist."""
    from app.pipeline.agent_context import get_rag_context

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)
    db = Session()

    try:
        from app.rag.models import RAGDocument, RAGChunk, RAGIndex, Repository, IndexingStatus
        import hashlib, json

        repo = Repository(name="TestRepo", repo_type="document_set", path="/tmp/test")
        db.add(repo)
        db.flush()

        index = RAGIndex(
            repository_id=repo.id,
            collection_name="test_collection",
            vector_size=64,
            is_active=True,
            status=IndexingStatus.completed,
        )
        db.add(index)
        db.flush()

        doc = RAGDocument(
            repository_id=repo.id,
            filename="test.md",
            content_hash=hashlib.sha256(b"test").hexdigest(),
            status=IndexingStatus.completed,
        )
        db.add(doc)
        db.flush()

        text = "This is a relevant knowledge base fragment about the platform."
        vector = [0.0] * 64
        for token in text.lower().split():
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:2], "big") % 64
            vector[idx] += 1.0
        norm = (sum(v * v for v in vector) or 1.0) ** 0.5
        vector = [v / norm for v in vector]

        chunk = RAGChunk(
            document_id=doc.id,
            text_content=text,
            vector_id=hashlib.sha256(f"{doc.id}:0".encode("utf-8")).hexdigest(),
            metadata_json={"embedding": vector, "source": "test.md"},
        )
        db.add(chunk)
        db.commit()

        ctx = get_rag_context(db, "platform knowledge base fragment")
        assert ctx, "RAG context should not be empty with matching chunks"
        assert "knowledge base" in ctx.lower(), "RAG context should include chunk text"
    finally:
        db.close()
