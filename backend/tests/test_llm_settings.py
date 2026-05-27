import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.llm.models import LLMModel, LLMProvider
from app.main import app
from app.security import encrypt_secret, mask_api_key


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
    app.state.testing_sessionlocal = TestingSessionLocal
    yield TestClient(app)
    app.dependency_overrides.clear()


def create_openai_provider(client: TestClient) -> dict:
    response = client.post(
        "/api/settings/llm/providers",
        json={"name": "OpenAI", "provider_type": "openai", "api_key": "sk-test-123456"},
    )
    assert response.status_code == 201
    return response.json()


def test_create_llm_provider(client):
    provider = create_openai_provider(client)

    assert provider["name"] == "OpenAI"
    assert provider["provider_type"] == "openai"
    assert provider["status"] == "unvalidated"


def test_provider_requires_type(client):
    response = client.post(
        "/api/settings/llm/providers",
        json={"name": "Broken", "api_key": "sk-test-123456"},
    )

    assert response.status_code == 422


def test_api_key_is_encrypted():
    encrypted = encrypt_secret("sk-test-123456")

    assert encrypted != "sk-test-123456"
    assert encrypted.startswith("enc:v1:")


def test_api_key_never_returns_plaintext(client):
    provider = create_openai_provider(client)

    payload = str(provider)

    assert "sk-test-123456" not in payload
    assert provider["masked_api_key"] == "sk-t...3456"


def test_mask_api_key():
    assert mask_api_key("sk-test-123456") == "sk-t...3456"
    assert mask_api_key(None) is None


@pytest.mark.parametrize(
    ("provider_type", "payload"),
    [
        ("openai", {"api_key": "sk-test-123456"}),
        ("anthropic", {"api_key": "sk-ant-test-123456"}),
        ("gemini", {"api_key": "gemini-test-123456"}),
        ("deepseek", {"api_key": "deepseek-test-123456"}),
        ("ollama", {"base_url": "http://mock-ollama"}),
    ],
)
def test_validate_provider_success(client, provider_type, payload):
    response = client.post(
        "/api/settings/llm/providers",
        json={"name": provider_type.title(), "provider_type": provider_type, **payload},
    )
    provider_id = response.json()["id"]

    validation = client.post(f"/api/settings/llm/providers/{provider_id}/validate")

    assert validation.status_code == 200
    assert validation.json()["status"] == "valid"
    assert validation.json()["discovered_models"]


def test_invalid_key_marks_provider_invalid(client):
    response = client.post(
        "/api/settings/llm/providers",
        json={"name": "OpenAI", "provider_type": "openai", "api_key": "invalid-key"},
    )
    provider_id = response.json()["id"]

    validation = client.post(f"/api/settings/llm/providers/{provider_id}/validate")

    assert validation.status_code == 200
    assert validation.json()["status"] == "invalid"
    assert validation.json()["discovered_models"] == []


def test_sync_models_creates_models(client):
    provider = create_openai_provider(client)
    client.post(f"/api/settings/llm/providers/{provider['id']}/validate")

    response = client.post(f"/api/settings/llm/providers/{provider['id']}/sync-models")

    assert response.status_code == 200
    assert len(response.json()["models"]) >= 1


def test_sync_models_updates_existing_models(client):
    provider = create_openai_provider(client)
    client.post(f"/api/settings/llm/providers/{provider['id']}/validate")

    response = client.post(f"/api/settings/llm/providers/{provider['id']}/sync-models")

    assert response.status_code == 200
    assert response.json()["models_updated"] >= 1


def test_sync_models_marks_removed_models_unavailable(client):
    provider = create_openai_provider(client)
    client.post(f"/api/settings/llm/providers/{provider['id']}/validate")
    db = app.state.testing_sessionlocal()
    db.add(
        LLMModel(
            provider_id=provider["id"],
            model_name="removed-model",
            display_name="Removed Model",
        )
    )
    db.commit()
    db.close()

    client.post(f"/api/settings/llm/providers/{provider['id']}/sync-models")
    models = client.get("/api/settings/llm/models").json()
    removed = next(model for model in models if model["model_name"] == "removed-model")

    assert removed["is_available"] is False


def test_set_default_model(client):
    provider = create_openai_provider(client)
    client.post(f"/api/settings/llm/providers/{provider['id']}/validate")
    model = client.get("/api/settings/llm/models").json()[0]

    response = client.post(f"/api/settings/llm/models/{model['id']}/set-default")

    assert response.status_code == 200
    assert response.json()["is_default"] is True


def test_only_one_default_model_per_provider(client):
    provider = create_openai_provider(client)
    client.post(f"/api/settings/llm/providers/{provider['id']}/validate")
    models = client.get("/api/settings/llm/models").json()

    client.post(f"/api/settings/llm/models/{models[0]['id']}/set-default")
    client.post(f"/api/settings/llm/models/{models[1]['id']}/set-default")
    refreshed = client.get("/api/settings/llm/models").json()

    defaults = [model for model in refreshed if model["is_default"]]
    assert len(defaults) == 1
    assert defaults[0]["id"] == models[1]["id"]
