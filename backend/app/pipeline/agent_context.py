"""
Unified context builder for ALL agent execution paths.

Injects: platform context, platform data, KB context, MCP tools catalog, RAG memory.
Used by: task_runner, platform routes, pipeline routes, agent sessions.
"""

import logging
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

_PLATFORM_CONTEXT = (
    "CONTEXTO DA PLATAFORMA (10KK AI Company OS):\n"
    "Você opera dentro da plataforma 10KK AI Company OS — sistema de orquestração de agentes de IA.\n"
    "- Frontend React 19 + Vite em http://localhost:5173\n"
    "- Backend FastAPI + PostgreSQL + Qdrant em http://localhost:8000\n"
    "- Módulos REAIS: Platform AI (orquestradora LLM), Task Board (kanban),\n"
    "  Pipelines (architecture→sprint_planning→development→code_review→qa→devops),\n"
    "  Organization (departamentos/times/agentes/roles), Chat (DMs e canais),\n"
    "  Projects (explorador de arquivos + Knowledge Base + Autodoc),\n"
    "  MCP, RAG, Scheduler, Budget, Remote Ops, Cyber, ITIL,\n"
    "  QA Browser (análise estrutural sem acesso real ao browser),\n"
    "  Human Approval, Canvas (grafos de workflow).\n"
    "- NÃO existe: e-commerce, formulário de contato, produtos, newsletter, carrinho.\n"
    "- Em tasks de QA/teste: analise APENAS os módulos REAIS listados acima."
)

_TOP_K = 5
_SCORE_THRESHOLD = 0.05
_MAX_CHUNK_CHARS = 800


def get_rag_context(db: Session, query_text: str) -> str:
    """Query RAG for Knowledge Base context (top chunks)."""
    if not query_text.strip():
        return ""
    try:
        from app.rag.service import query_repository
        results = query_repository(db, query_text, None, _TOP_K, _SCORE_THRESHOLD)
    except Exception as exc:
        logger.warning("RAG context query failed: %s", exc)
        return ""

    if not results:
        return ""

    lines = ["## Contexto do Conhecimento (RAG)\n"]
    for r in results:
        src = r.get("source", "")
        source_name = Path(src).name if src and src != "rag" else "documento"
        text = r["text"]
        if len(text) > _MAX_CHUNK_CHARS:
            text = text[:_MAX_CHUNK_CHARS] + "\n[...]"
        lines.append(f"**{source_name}** (relevância: {r['score']:.2f})\n```\n{text}\n```")
    return "\n\n".join(lines)


def get_mcp_tools_context(db: Session) -> str:
    """List all available MCP tools formatted for agent use."""
    try:
        from app.mcp.models import MCPServer
        servers = db.query(MCPServer).order_by(MCPServer.created_at).all()
        if not servers:
            return ""

        lines = ["## Ferramentas MCP Disponíveis\n"]
        active_count = 0
        for server in servers:
            if not server.is_active:
                continue
            tools = [t for t in server.tools if t.is_active]
            if not tools:
                continue
            active_count += 1
            lines.append(f"### Servidor: {server.name} (command: `{server.command}`)")
            for tool in tools:
                flags = []
                if tool.is_sensitive:
                    flags.append("SENSITIVE")
                if tool.requires_approval:
                    flags.append("REQUIRES_APPROVAL")
                flag_str = f" [{', '.join(flags)}]" if flags else ""
                lines.append(f"- **{tool.name}**{flag_str}: {tool.description or 'Sem descrição.'}")
                if tool.input_schema and tool.input_schema.get("properties"):
                    props = []
                    for prop_name, prop_info in tool.input_schema["properties"].items():
                        ptype = prop_info.get("type", "string")
                        pdesc = prop_info.get("description", "")
                        required = prop_name in (tool.input_schema.get("required") or [])
                        req_mark = " [obrigatório]" if required else ""
                        props.append(f"  - `{prop_name}` ({ptype}){req_mark}: {pdesc}")
                    if props:
                        lines.append(f"  Parâmetros:\n" + "\n".join(props))
            lines.append("")

        if active_count == 0:
            return ""
        return "\n".join(lines)
    except Exception as exc:
        logger.warning("MCP tools context failed: %s", exc)
        return ""


def get_platform_data_context(db: Session, keywords: str) -> str:
    """Query real platform data based on keywords."""
    try:
        from app.pipeline.platform_context import get_platform_data_context as _fetch
        text = keywords or ""

        class _TaskLike:
            def __init__(self):
                self.task_type = ""
                self.title = ""
                self.description = text

        return _fetch(db, _TaskLike())
    except Exception as exc:
        logger.warning("Platform data context failed: %s", exc)
        return ""


def get_rag_memory(db: Session, query: str) -> str:
    """Query RAG memory (chat history repository)."""
    if not query.strip():
        return ""
    try:
        from app.rag.models import Repository
        chat_repo = db.query(Repository).filter(Repository.name == "chat-memory").first()
        if not chat_repo:
            return ""
        from app.rag.service import query_repository
        results = query_repository(db, query, chat_repo.id, _TOP_K, _SCORE_THRESHOLD)
    except Exception as exc:
        logger.warning("RAG memory query failed: %s", exc)
        return ""

    if not results:
        return ""

    lines = ["## Memória de Conversas (RAG)\n"]
    for r in results:
        text = r["text"]
        if len(text) > _MAX_CHUNK_CHARS:
            text = text[:_MAX_CHUNK_CHARS] + "\n[...]"
        lines.append(f"(relevância: {r['score']:.2f})\n```\n{text}\n```")
    return "\n\n".join(lines)


def build_agent_context(
    db: Session,
    task_or_session: Any,
    agent: Any,
    *,
    include_platform_context: bool = True,
    include_platform_data: bool = True,
    include_kb: bool = True,
    include_mcp: bool = True,
    include_rag_memory: bool = False,
) -> str:
    """Build comprehensive context for any agent execution.

    Returns a Markdown-formatted string containing all requested context sections.
    """
    sections: list[str] = []

    if include_platform_context:
        sections.append(_PLATFORM_CONTEXT)

    query_text = _extract_query_text(task_or_session)

    if include_mcp:
        mcp = get_mcp_tools_context(db)
        if mcp:
            sections.append("\n\n---\n" + mcp)

    if include_platform_data and query_text:
        pdata = get_platform_data_context(db, query_text)
        if pdata:
            sections.append("\n\n---\n" + pdata)

    if include_kb and query_text:
        kb = get_rag_context(db, query_text)
        if kb:
            sections.append("\n\n---\n" + kb)

    if include_rag_memory and query_text:
        mem = get_rag_memory(db, query)
        if mem:
            sections.append("\n\n---\n" + mem)

    return "\n".join(sections)


def _extract_query_text(task_or_session: Any) -> str:
    """Extract a searchable text string from a task or session."""
    parts = []
    for attr in ("title", "topic", "goal", "description", "context"):
        val = getattr(task_or_session, attr, None) or ""
        if val:
            parts.append(str(val))
    return " ".join(parts)
