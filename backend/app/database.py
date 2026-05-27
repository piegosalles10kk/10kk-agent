from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    pass


def make_engine(database_url: str):
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    return create_engine(database_url, connect_args=connect_args, pool_pre_ping=True)


engine = make_engine(get_settings().database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def init_db() -> None:
    from app.agent_session import models as agent_session_models  # noqa: F401
    from app.budget import models as budget_models  # noqa: F401
    from app.pipeline import models as pipeline_models  # noqa: F401
    from app.projects import models as projects_models  # noqa: F401
    from app.chat import models as chat_models  # noqa: F401
    from app.coding import models as coding_models  # noqa: F401
    from app.cyber import models as cyber_models  # noqa: F401
    from app.hiring import models as hiring_models  # noqa: F401
    from app.human_approval import models as human_approval_models  # noqa: F401
    from app.itil import models as itil_models  # noqa: F401
    from app.llm import models  # noqa: F401
    from app.mcp import models as mcp_models  # noqa: F401
    from app.observability import models as observability_models  # noqa: F401
    from app.organization import models as organization_models  # noqa: F401
    from app.platform import models as platform_models  # noqa: F401
    from app.policy import models as policy_models  # noqa: F401
    from app.qa_browser import models as qa_browser_models  # noqa: F401
    from app.remote_ops import models as remote_ops_models  # noqa: F401
    from app.scheduler import models as scheduler_models  # noqa: F401
    from app.rag import models as rag_models  # noqa: F401
    from app.workflow import models as workflow_models  # noqa: F401
    from app.agent_routes import AgentNode  # noqa: F401

    if engine.dialect.name == "postgresql":
        with engine.begin() as conn:
            # Phase 1: Drop tables with schema changes so create_all rebuilds them
            conn.execute(text("DROP TABLE IF EXISTS allowlisted_commands CASCADE"))
            conn.execute(text("DROP TABLE IF EXISTS command_runs CASCADE"))
            conn.execute(text("DROP TABLE IF EXISTS session_records CASCADE"))
            conn.execute(text("DROP TABLE IF EXISTS remote_hosts CASCADE"))
            conn.execute(text("DROP TABLE IF EXISTS ssh_credentials CASCADE"))
            conn.execute(text("DROP TABLE IF EXISTS scan_jobs CASCADE"))
            conn.execute(text("DROP TABLE IF EXISTS scanner_configs CASCADE"))
            # Phase 2: Unified ITIL-TaskBoard - drop pipeline_tasks for schema rebuild
            conn.execute(text("DROP TABLE IF EXISTS pipeline_tasks CASCADE"))
            conn.execute(text("DROP TABLE IF EXISTS ticket_steps CASCADE"))

    Base.metadata.create_all(bind=engine)
    if engine.dialect.name == "postgresql":
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE IF EXISTS agents ALTER COLUMN model_id DROP NOT NULL"))
            conn.execute(text("ALTER TABLE IF EXISTS pipeline_tasks ALTER COLUMN stage_id DROP NOT NULL"))
            conn.execute(text("ALTER TABLE IF EXISTS pipeline_tasks ALTER COLUMN run_id DROP NOT NULL"))
            conn.execute(text("ALTER TABLE IF EXISTS pipeline_tasks ADD COLUMN IF NOT EXISTS task_origin VARCHAR DEFAULT 'manual'"))
            conn.execute(text("ALTER TABLE IF EXISTS pipeline_runs ADD COLUMN IF NOT EXISTS project_id VARCHAR REFERENCES projects(id)"))
            conn.execute(text("ALTER TABLE IF EXISTS pipeline_tasks ADD COLUMN IF NOT EXISTS project_id VARCHAR REFERENCES projects(id)"))
            conn.execute(text(
                "UPDATE llm_models SET supports_json = TRUE "
                "WHERE provider_id IN (SELECT id FROM llm_providers WHERE provider_type = 'ollama')"
            ))
            conn.execute(text("ALTER TABLE IF EXISTS incidents ADD COLUMN IF NOT EXISTS assigned_department_id VARCHAR(36) REFERENCES departments(id)"))
            conn.execute(text("ALTER TABLE IF EXISTS incidents ADD COLUMN IF NOT EXISTS assigned_team_id VARCHAR(36) REFERENCES teams(id)"))
            conn.execute(text("ALTER TABLE IF EXISTS incidents ADD COLUMN IF NOT EXISTS assigned_agent_id VARCHAR(36) REFERENCES agents(id)"))
            conn.execute(text("ALTER TABLE IF EXISTS incidents ADD COLUMN IF NOT EXISTS requester_name VARCHAR(160)"))
            conn.execute(text("ALTER TABLE IF EXISTS incidents ADD COLUMN IF NOT EXISTS source VARCHAR(80) DEFAULT 'manual'"))
            # Phase 1: Cyber columns on existing tables
            conn.execute(text("ALTER TABLE IF EXISTS security_findings ADD COLUMN IF NOT EXISTS cwe_id VARCHAR"))
            conn.execute(text("ALTER TABLE IF EXISTS security_findings ADD COLUMN IF NOT EXISTS source VARCHAR"))
            conn.execute(text("ALTER TABLE IF EXISTS red_team_runs ADD COLUMN IF NOT EXISTS scanner_config_id VARCHAR"))
            # Phase 1: Workflow columns on existing tables
            conn.execute(text("ALTER TABLE IF EXISTS graphs ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ"))
            conn.execute(text("ALTER TABLE IF EXISTS workflow_nodes ADD COLUMN IF NOT EXISTS position_x FLOAT"))
            conn.execute(text("ALTER TABLE IF EXISTS workflow_nodes ADD COLUMN IF NOT EXISTS position_y FLOAT"))
            conn.execute(text("ALTER TABLE IF EXISTS workflow_edges ADD COLUMN IF NOT EXISTS condition JSONB"))


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
