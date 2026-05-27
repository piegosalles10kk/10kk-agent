import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.agent_session.routes import router as agent_session_router
from app.monitors.routes import router as monitors_router
from app.projects.routes import router as projects_router
from app.budget.routes import router as budget_router
from app.bootstrap.routes import router as bootstrap_router
from app.pipeline.routes import router as pipeline_router
from app.coding.routes import router as coding_router
from app.core.config import get_settings
from app.chat.routes import router as chat_router
from app.cyber.routes import router as cyber_router
from app.database import init_db
from app.hiring.routes import router as hiring_router
from app.human_approval.routes import router as human_approval_router
from app.mcp.routes import router as mcp_router
from app.itil.routes import router as itil_router
from app.rag.routes import router as rag_router
from app.scheduler.routes import router as scheduler_router
from app.llm.routes import router as llm_router
from app.observability.routes import router as observability_router
from app.organization.routes import router as organization_router
from app.policy.routes import router as policy_router
from app.platform.routes import agent_websocket, router as platform_router
from app.qa_browser.routes import router as qa_browser_router
from app.remote_ops.routes import router as remote_ops_router
from app.service_checks import collect_service_statuses
from app.workflow.routes import router as workflow_router
from app.agent_routes import agent_router, download_router

settings = get_settings()
logger = logging.getLogger(__name__)

app = FastAPI(title=settings.app_name)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin, "http://frontend:5173", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response

app.include_router(llm_router, prefix="/api/settings/llm")
app.include_router(llm_router, prefix="/api/llm")
app.include_router(organization_router)
app.include_router(projects_router)
app.include_router(monitors_router)
app.include_router(agent_session_router)
app.include_router(pipeline_router)
app.include_router(chat_router)
app.include_router(budget_router)
app.include_router(bootstrap_router)
app.include_router(workflow_router)
app.include_router(coding_router)
app.include_router(cyber_router)
app.include_router(hiring_router)
app.include_router(human_approval_router)
app.include_router(mcp_router)
app.include_router(scheduler_router)
app.include_router(observability_router)
app.include_router(policy_router)
app.include_router(platform_router)
app.include_router(rag_router)
app.include_router(itil_router)
app.include_router(qa_browser_router)
app.include_router(remote_ops_router)
app.include_router(agent_router)
app.include_router(download_router)
app.websocket("/ws/agent")(agent_websocket)


@app.on_event("startup")
def on_startup() -> None:
    try:
        init_db()
    except Exception as exc:
        logger.warning("Database initialization skipped: %s", exc.__class__.__name__)
    try:
        from app.monitors import scheduler as monitor_scheduler
        monitor_scheduler.start()
    except Exception as exc:
        logger.warning("Monitor scheduler failed to start: %s", exc)
    try:
        from app.pipeline import task_runner
        task_runner.start()
    except Exception as exc:
        logger.warning("Task runner failed to start: %s", exc)
    try:
        from app.platform.proactive import proactive_loop
        proactive_loop.start()
    except Exception as exc:
        logger.warning("Proactive loop failed to start: %s", exc)


@app.get("/health")
def health() -> dict:
    services = collect_service_statuses(settings)
    return {
        "ok": all(service.ok for service in services),
        "app": settings.app_name,
        "environment": settings.app_env,
        "services": {
            service.name: {"ok": service.ok, "detail": service.detail}
            for service in services
        },
    }


@app.get("/settings")
def read_settings() -> dict:
    return {
        "app_name": settings.app_name,
        "environment": settings.app_env,
        "litellm_base_url": settings.litellm_base_url,
    }
