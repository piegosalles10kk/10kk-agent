import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, get_db
from app.qa_browser.models import TestRunStatus

# Setup test database
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_qa.db"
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

def test_create_test_plan():
    response = client.post(
        "/api/browser-tests/plans",
        json={
            "name": "Login Flow",
            "target_url": "http://localhost:5173/login",
            "steps_json": [{"action": "type", "selector": "#user", "value": "test"}]
        }
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Login Flow"
    assert data["target_url"] == "http://localhost:5173/login"

def test_list_plans():
    client.post("/api/browser-tests/plans", json={"name": "P1", "target_url": "http://t1"})
    client.post("/api/browser-tests/plans", json={"name": "P2", "target_url": "http://t2"})
    
    response = client.get("/api/browser-tests/plans")
    assert response.status_code == 200
    assert len(response.json()) == 2

def test_trigger_run():
    plan_resp = client.post("/api/browser-tests/plans", json={"name": "Run Test", "target_url": "http://t1"})
    plan_id = plan_resp.json()["id"]
    
    response = client.post(f"/api/browser-tests/plans/{plan_id}/run")
    assert response.status_code == 200
    assert response.json()["status"] == "running"

def test_list_artifacts_empty():
    response = client.get("/api/browser-tests/runs/invalid-run/artifacts")
    assert response.status_code == 200
    assert response.json() == []
