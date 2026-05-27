from fastapi.testclient import TestClient

from app.main import app
from app.service_checks import ServiceStatus


def test_healthcheck_returns_ok(monkeypatch):
    monkeypatch.setattr(
        "app.main.collect_service_statuses",
        lambda _settings: [
            ServiceStatus("postgres", True, "connected"),
            ServiceStatus("redis", True, "connected"),
            ServiceStatus("qdrant", True, "ready"),
        ],
    )

    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json()["ok"] is True


def test_healthcheck_reports_service_statuses(monkeypatch):
    monkeypatch.setattr(
        "app.main.collect_service_statuses",
        lambda _settings: [ServiceStatus("postgres", False, "ConnectionError")],
    )

    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json()["ok"] is False
    assert response.json()["services"]["postgres"]["detail"] == "ConnectionError"

