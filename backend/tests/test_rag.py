import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, get_db
from app.rag.models import RepositoryType

# Setup test database
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_rag.db"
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

def test_create_repository():
    response = client.post(
        "/api/rag/repositories",
        json={
            "name": "Local Documentation",
            "repo_type": "local_folder",
            "path": "/docs/internal"
        }
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Local Documentation"
    assert data["path"] == "/docs/internal"

def test_list_repositories():
    client.post("/api/rag/repositories", json={"name": "Repo 1", "path": "/p1"})
    client.post("/api/rag/repositories", json={"name": "Repo 2", "path": "/p2"})
    
    response = client.get("/api/rag/repositories")
    assert response.status_code == 200
    assert len(response.json()) == 2

def test_trigger_indexing():
    repo_resp = client.post("/api/rag/repositories", json={"name": "Index Test", "path": "/p1"})
    repo_id = repo_resp.json()["id"]
    response = client.post(f"/api/rag/repositories/{repo_id}/index")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "queued"
    assert "job_id" in data


def test_trigger_indexing_invalid_repo():
    response = client.post("/api/rag/repositories/nonexistent/index")
    assert response.status_code == 404


def test_query_rag():
    response = client.post("/api/rag/query", json={"query": "How to deploy?", "top_k": 3})
    assert response.status_code == 200
    data = response.json()
    assert data["query"] == "How to deploy?"
    assert len(data["results"]) > 0


# RAG Indexes
def test_create_rag_index():
    repo = client.post("/api/rag/repositories", json={"name": "Repo for Index", "path": "/repo"}).json()
    resp = client.post("/api/rag/indexes", json={
        "repository_id": repo["id"],
        "collection_name": "my_collection",
        "embedding_model": "text-embedding-ada-002",
        "vector_size": 1536,
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["collection_name"] == "my_collection"
    assert data["status"] == "pending"
    assert data["document_count"] == 0


def test_rag_index_requires_valid_repo():
    resp = client.post("/api/rag/indexes", json={
        "repository_id": "nonexistent",
        "collection_name": "bad_collection",
    })
    assert resp.status_code == 404


def test_list_rag_indexes():
    repo = client.post("/api/rag/repositories", json={"name": "Repo List", "path": "/list"}).json()
    client.post("/api/rag/indexes", json={"repository_id": repo["id"], "collection_name": "col1"})
    client.post("/api/rag/indexes", json={"repository_id": repo["id"], "collection_name": "col2"})
    resp = client.get("/api/rag/indexes")
    assert resp.status_code == 200
    assert len(resp.json()) >= 2


def test_get_rag_index(client_fixture=None):
    repo = client.post("/api/rag/repositories", json={"name": "Repo Get", "path": "/get"}).json()
    idx = client.post("/api/rag/indexes", json={"repository_id": repo["id"], "collection_name": "get_col"}).json()
    resp = client.get(f"/api/rag/indexes/{idx['id']}")
    assert resp.status_code == 200
    assert resp.json()["id"] == idx["id"]


# Embedding Jobs
def test_embedding_job_created_on_index_trigger():
    repo = client.post("/api/rag/repositories", json={"name": "Embed Repo", "path": "/embed"}).json()
    trigger_resp = client.post(f"/api/rag/repositories/{repo['id']}/index").json()
    job_id = trigger_resp["job_id"]

    resp = client.get(f"/api/rag/embedding-jobs/{job_id}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "queued"
    assert data["repository_id"] == repo["id"]


def test_list_embedding_jobs():
    repo = client.post("/api/rag/repositories", json={"name": "List Embed", "path": "/le"}).json()
    client.post(f"/api/rag/repositories/{repo['id']}/index")
    client.post(f"/api/rag/repositories/{repo['id']}/index")
    resp = client.get(f"/api/rag/embedding-jobs?repository_id={repo['id']}")
    assert resp.status_code == 200
    assert len(resp.json()) >= 2
