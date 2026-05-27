"""
KB context helper for task execution.

Queries the project's knowledge base (or global KB if no project) using the task
title + description as a semantic search query, then formats the top results as a
Markdown section to be injected into the agent prompt.
"""

import logging
from pathlib import Path

from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

_TOP_K = 5
_SCORE_THRESHOLD = 0.05
_MAX_CHUNK_CHARS = 800  # truncate very long chunks in the prompt


def get_task_kb_context(db: Session, task) -> str:
    """
    Returns a Markdown section with relevant KB chunks for the task.
    Looks up project from task.project_id or task.run_id → run.project_id.
    Falls back to global KB search if no project is linked.
    Returns "" if nothing relevant is found.
    """
    from app.rag.service import query_repository

    repository_id, project_name = _resolve_project(db, task)

    query = f"{task.title} {task.description or ''}".strip()
    if not query:
        return ""

    try:
        results = query_repository(db, query, repository_id, _TOP_K, _SCORE_THRESHOLD)
    except Exception as exc:
        logger.warning("KB context query failed: %s", exc)
        return ""

    if not results:
        return ""

    label = f"projeto: {project_name}" if project_name else "base de conhecimento global"
    lines = [f"## Contexto Relevante ({label})\n"]
    for r in results:
        src = r.get("source", "")
        source_name = Path(src).name if src and src != "rag" else "documento"
        text = r["text"]
        if len(text) > _MAX_CHUNK_CHARS:
            text = text[:_MAX_CHUNK_CHARS] + "\n[...]"
        lines.append(f"**{source_name}** (relevância: {r['score']:.2f})\n```\n{text}\n```")

    return "\n\n".join(lines)


def _resolve_project(db: Session, task) -> tuple[str | None, str | None]:
    """Returns (repository_id, project_name) for the task, or (None, None)."""
    try:
        from app.projects.models import Project

        # 1. Direct project_id on the task (standalone tasks)
        project_id = getattr(task, "project_id", None)

        # 2. Inherit from the pipeline run
        if not project_id and getattr(task, "run_id", None):
            from app.pipeline.models import PipelineRun
            run = db.get(PipelineRun, task.run_id)
            if run:
                project_id = getattr(run, "project_id", None)

        if not project_id:
            return None, None

        project = db.get(Project, project_id)
        if not project:
            return None, None

        return project.repository_id, project.name

    except Exception as exc:
        logger.debug("_resolve_project error: %s", exc)
        return None, None
