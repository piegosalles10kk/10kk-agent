from sqlalchemy import text
from sqlalchemy.engine import Engine, create_engine

from app.core.config import Settings


def create_database_engine(settings: Settings) -> Engine:
    return create_engine(settings.database_url, pool_pre_ping=True)


def check_database(engine: Engine) -> bool:
    with engine.connect() as connection:
        return connection.execute(text("select 1")).scalar_one() == 1

