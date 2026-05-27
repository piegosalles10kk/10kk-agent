from app.core.config import Settings
from app.db import check_database
from app.service_checks import check_postgres, check_qdrant, check_redis


def test_database_connection_available(monkeypatch):
    monkeypatch.setattr("app.service_checks.create_database_engine", lambda _settings: object())
    monkeypatch.setattr("app.service_checks.check_database", lambda _engine: True)

    status = check_postgres(Settings())

    assert status.ok is True
    assert status.name == "postgres"


def test_redis_connection_available(monkeypatch):
    class FakeRedis:
        def ping(self):
            return True

    class FakeRedisFactory:
        @staticmethod
        def from_url(_url, socket_connect_timeout):
            return FakeRedis()

    monkeypatch.setattr("app.service_checks.redis.Redis", FakeRedisFactory)

    status = check_redis(Settings())

    assert status.ok is True
    assert status.name == "redis"


def test_qdrant_connection_available(monkeypatch):
    class FakeResponse:
        status_code = 200

    monkeypatch.setattr("app.service_checks.httpx.get", lambda _url, timeout: FakeResponse())

    status = check_qdrant(Settings())

    assert status.ok is True
    assert status.name == "qdrant"


def test_check_database_uses_select_one(monkeypatch):
    class FakeResult:
        def scalar_one(self):
            return 1

    class FakeConnection:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def execute(self, statement):
            assert "select 1" in str(statement)
            return FakeResult()

    class FakeEngine:
        def connect(self):
            return FakeConnection()

    assert check_database(FakeEngine()) is True

