from dataclasses import dataclass

import httpx
import redis

from app.core.config import Settings
from app.db import check_database, create_database_engine


@dataclass(frozen=True)
class ServiceStatus:
    name: str
    ok: bool
    detail: str


def check_postgres(settings: Settings) -> ServiceStatus:
    try:
        engine = create_database_engine(settings)
        ok = check_database(engine)
        return ServiceStatus("postgres", ok, "connected" if ok else "unavailable")
    except Exception as exc:
        return ServiceStatus("postgres", False, exc.__class__.__name__)


def check_redis(settings: Settings) -> ServiceStatus:
    try:
        client = redis.Redis.from_url(settings.redis_url, socket_connect_timeout=1)
        ok = client.ping()
        return ServiceStatus("redis", bool(ok), "connected" if ok else "unavailable")
    except Exception as exc:
        return ServiceStatus("redis", False, exc.__class__.__name__)


def check_qdrant(settings: Settings) -> ServiceStatus:
    try:
        response = httpx.get(f"{settings.qdrant_url}/readyz", timeout=1)
        ok = response.status_code == 200
        return ServiceStatus("qdrant", ok, "ready" if ok else f"http_{response.status_code}")
    except Exception as exc:
        return ServiceStatus("qdrant", False, exc.__class__.__name__)


def collect_service_statuses(settings: Settings) -> list[ServiceStatus]:
    return [
        check_postgres(settings),
        check_redis(settings),
        check_qdrant(settings),
    ]

