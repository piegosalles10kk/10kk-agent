import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, get_db

# Setup test database
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_governance.db"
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

def test_audit_log_listing():
    response = client.get("/api/audit")
    assert response.status_code == 200
    assert isinstance(response.json(), list)

def test_create_policy():
    response = client.post(
        "/api/policies",
        json={
            "name": "Max Token Policy",
            "description": "Limit tokens per agent action",
            "rule_definition": {"max_tokens": 50000}
        }
    )
    assert response.status_code == 201
    assert response.json()["name"] == "Max Token Policy"

def test_toggle_policy():
    p = client.post("/api/policies", json={"name": "P1"}).json()
    response = client.patch(f"/api/policies/{p['id']}/toggle")
    assert response.status_code == 200
    assert response.json()["is_active"] is False

def test_audit_filter_by_actor():
    response = client.get("/api/audit", params={"actor_id": "non-existent"})
    assert response.status_code == 200
    assert len(response.json()) == 0
