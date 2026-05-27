import tempfile
from pathlib import Path
from unittest.mock import patch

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


@pytest.fixture()
def tmp_project(tmp_path: Path) -> Path:
    (tmp_path / "main.py").write_text("print('hello')")
    (tmp_path / "README.md").write_text("# My Project\nStack: Python")
    sub = tmp_path / "src"
    sub.mkdir()
    (sub / "utils.py").write_text("def add(a, b): return a + b")
    return tmp_path


# ── CRUD ──────────────────────────────────────────────────────────────────────

def test_create_project(client):
    resp = client.post("/api/projects", json={"name": "CalcApp", "description": "HTML calc"})

    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "CalcApp"
    assert data["repository_id"] is None


def test_list_projects(client):
    client.post("/api/projects", json={"name": "A"})
    client.post("/api/projects", json={"name": "B"})

    resp = client.get("/api/projects")

    assert resp.status_code == 200
    assert len(resp.json()) == 2


def test_list_projects_filtered_by_org(client):
    resp_org = client.post("/api/organizations", json={"name": "Acme"})
    org_id = resp_org.json()["id"]
    client.post("/api/projects", json={"name": "Org Project", "organization_id": org_id})
    client.post("/api/projects", json={"name": "No Org"})

    resp = client.get(f"/api/projects?organization_id={org_id}")

    assert resp.status_code == 200
    assert len(resp.json()) == 1
    assert resp.json()[0]["name"] == "Org Project"


def test_get_project(client):
    project = client.post("/api/projects", json={"name": "X"}).json()

    resp = client.get(f"/api/projects/{project['id']}")

    assert resp.status_code == 200
    assert resp.json()["id"] == project["id"]


def test_get_project_not_found(client):
    resp = client.get("/api/projects/nonexistent")

    assert resp.status_code == 404


def test_delete_project(client):
    project = client.post("/api/projects", json={"name": "ToDelete"}).json()

    resp = client.delete(f"/api/projects/{project['id']}")

    assert resp.status_code == 204
    assert client.get(f"/api/projects/{project['id']}").status_code == 404


# ── File Tree ─────────────────────────────────────────────────────────────────

def test_list_files(client, tmp_project):
    project = client.post("/api/projects", json={"name": "P", "local_path": str(tmp_project)}).json()

    resp = client.get(f"/api/projects/{project['id']}/files")

    assert resp.status_code == 200
    names = [n["name"] for n in resp.json()]
    assert "README.md" in names
    assert "main.py" in names
    assert "src" in names


def test_list_files_no_path(client):
    project = client.post("/api/projects", json={"name": "NoPath"}).json()

    resp = client.get(f"/api/projects/{project['id']}/files")

    assert resp.status_code == 400


def test_list_files_invalid_path(client):
    project = client.post("/api/projects", json={"name": "Bad", "local_path": "/nonexistent/path"}).json()

    resp = client.get(f"/api/projects/{project['id']}/files")

    assert resp.status_code == 404


# ── Ingest ────────────────────────────────────────────────────────────────────

def test_ingest_project(client, tmp_project):
    project = client.post("/api/projects", json={"name": "Ingest", "local_path": str(tmp_project)}).json()

    resp = client.post(f"/api/projects/{project['id']}/ingest")

    assert resp.status_code == 200
    data = resp.json()
    assert data["documents"] >= 2
    assert data["chunks"] >= 1

    # repository_id should now be set
    updated = client.get(f"/api/projects/{project['id']}").json()
    assert updated["repository_id"] is not None


def test_ingest_project_no_path(client):
    project = client.post("/api/projects", json={"name": "NoPath"}).json()

    resp = client.post(f"/api/projects/{project['id']}/ingest")

    assert resp.status_code == 400


# ── KB ────────────────────────────────────────────────────────────────────────

def test_add_kb_document(client):
    project = client.post("/api/projects", json={"name": "KBProj"}).json()

    resp = client.post(f"/api/projects/{project['id']}/kb/documents", json={
        "title": "architecture.md",
        "content": "We use FastAPI and PostgreSQL. The stack is Python + React.",
    })

    assert resp.status_code == 201
    data = resp.json()
    assert "document_id" in data
    assert data["chunks"] >= 1


def test_query_kb_returns_results(client):
    project = client.post("/api/projects", json={"name": "KBQuery"}).json()
    client.post(f"/api/projects/{project['id']}/kb/documents", json={
        "title": "stack.md",
        "content": "Our stack is FastAPI, PostgreSQL, and React with Vite.",
    })

    resp = client.post(f"/api/projects/{project['id']}/kb/query", json={"query": "FastAPI stack", "top_k": 3})

    assert resp.status_code == 200
    results = resp.json()
    assert len(results) >= 1
    assert "text" in results[0]
    assert "score" in results[0]


def test_query_kb_empty_project(client):
    project = client.post("/api/projects", json={"name": "Empty"}).json()

    resp = client.post(f"/api/projects/{project['id']}/kb/query", json={"query": "anything"})

    assert resp.status_code == 200
    assert resp.json() == []


# ── Autodoc ───────────────────────────────────────────────────────────────────

def test_autodoc_generates_and_saves_document(client):
    project = client.post("/api/projects", json={"name": "AutoDocProj"}).json()
    client.post(f"/api/projects/{project['id']}/kb/documents", json={
        "title": "src.md",
        "content": "FastAPI backend with PostgreSQL. React frontend. Docker Compose.",
    })

    with patch("app.projects.routes.call_llm_text", return_value=("# Documentação\nStack: FastAPI + React", 50)):
        resp = client.post(f"/api/projects/{project['id']}/kb/autodoc")

    assert resp.status_code == 200
    data = resp.json()
    assert "document_id" in data
    assert "preview" in data
    assert "Documentação" in data["preview"]


def test_autodoc_fails_gracefully_without_llm(client):
    project = client.post("/api/projects", json={"name": "NoLLM"}).json()

    with patch("app.projects.routes.call_llm_text", side_effect=Exception("no model")):
        resp = client.post(f"/api/projects/{project['id']}/kb/autodoc")

    assert resp.status_code == 503
