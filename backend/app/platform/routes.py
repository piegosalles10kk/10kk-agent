import asyncio
import json
import threading
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.chat.models import ChatMessage, ChatMessageSender, ChatThread, ChatThreadType
from app.database import get_db
from app.llm.caller import LLMCallError, call_llm, call_llm_text, model_supports_json
from app.llm.models import LLMModel
from app.mcp.models import MCPPermissionLevel, MCPServer, MCPTool, MCPToolPermission
from app.organization.models import Agent, Department, Organization, Role, Team
from app.chat.memory import maybe_store_chat_memory
from app.rag.service import query_repository
from app.remote_ops.models import RemoteHost
from app.scheduler.models import AgentRoutine, ScheduledJob
from app.workflow.models import Graph, GraphVersion, WorkflowEdge, WorkflowNode
from app.platform.models import PlatformChatMessage, PlatformSettings
from app.agent_session.models import AgentSession, AgentSessionParticipant
from app.agent_session.service import AgentSessionService
from app.pipeline.models import (
    PipelineRun, PipelineStage, PipelineStatus, PipelineTask,
    SOFTWARE_PIPELINE_STAGES, STAGE_LABELS, TaskStatus,
)
from app.platform.schemas import (
    AgentModelRecommendation,
    ApplyModelPlanRequest,
    ModelPlanRequest,
    ModelPlanResponse,
    PlatformChatMessageCreate,
    PlatformChatMessageRead,
    PlatformSettingsRead,
    PlatformSettingsUpdate,
)

router = APIRouter(prefix="/api/platform", tags=["platform-ai"])
PLATFORM_SETTINGS_KEY = "default"


class _WSManager:
    """Bridges sync route handlers to async WebSocket connections."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._connections: list[WebSocket] = []
        self._loop: asyncio.AbstractEventLoop | None = None

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        with self._lock:
            self._connections.append(ws)
            self._loop = asyncio.get_running_loop()

    def disconnect(self, ws: WebSocket) -> None:
        with self._lock:
            self._connections[:] = [c for c in self._connections if c is not ws]

    async def _broadcast(self, event: dict) -> None:
        dead: list[WebSocket] = []
        with self._lock:
            conns = list(self._connections)
        for ws in conns:
            try:
                await ws.send_json(event)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)

    def emit(self, event: dict) -> None:
        """Call from sync code. Schedules the broadcast on the async event loop."""
        with self._lock:
            loop = self._loop
        if loop and not loop.is_closed():
            asyncio.run_coroutine_threadsafe(self._broadcast(event), loop)


_ws = _WSManager()


@router.websocket("/chat/ws")
async def platform_chat_ws(websocket: WebSocket) -> None:
    await _ws.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        _ws.disconnect(websocket)


def require(db: Session, model, entity_id: str, name: str):
    entity = db.get(model, entity_id)
    if not entity:
        raise HTTPException(status_code=404, detail=f"{name} not found")
    return entity


def model_price_per_1m_brl(model: LLMModel) -> float:
    name = model.model_name.lower()
    provider = model.provider.provider_type.value.lower()
    if provider == "ollama" or "local" in name:
        return 0.0
    if "flash" in name:
        return 0.60
    if "gpt-4o-mini" in name or "mini" in name:
        return 0.90
    if "haiku" in name:
        return 4.80
    if "deepseek" in provider or "deepseek" in name:
        return 1.20
    if "gemini" in name and "pro" in name:
        return 7.50
    if "gpt-4o" in name:
        return 15.00
    if "sonnet" in name:
        return 18.00
    if "opus" in name:
        return 75.00
    return 5.00


def model_tier(model: LLMModel) -> int:
    name = model.model_name.lower()
    if any(fragment in name for fragment in ["gpt-5.5-pro", "gpt-5.4-pro", "gpt-5.2-pro", "gpt-5-pro", "opus"]):
        return 6
    if any(fragment in name for fragment in ["gpt-5.5", "gpt-5.4", "gpt-5.3", "gpt-5.2", "gpt-5.1", "gpt-5", "o3", "o4"]):
        if any(fragment in name for fragment in ["mini", "nano"]):
            return 3
        return 5
    if "gpt-4o" in name and "mini" not in name:
        return 4
    if "sonnet" in name or "pro" in name:
        return 3
    if "mini" in name or "haiku" in name or "deepseek" in name:
        return 2
    if "flash" in name or "ollama" in name:
        return 1
    return 2


def agent_required_tier(agent: Agent) -> tuple[int, str]:
    text = f"{agent.name} {agent.role.name if agent.role else ''} {agent.team.name if agent.team else ''}".lower()
    if any(word in text for word in ["arquit", "architect", "cyber", "red team", "security", "po", "product owner", "pm", "manager"]):
        return 3, "high"
    if any(word in text for word in ["qa", "devops", "deploy", "designer", "ux", "backend", "frontend", "developer", "dev"]):
        return 2, "balanced"
    return 1, "economy"


def build_model_plan(
    db: Session,
    organization_id: str,
    monthly_budget_brl: float,
    expected_monthly_tokens_per_agent: int,
    performance_bias: str,
) -> ModelPlanResponse:
    organization = require(db, Organization, organization_id, "Organization")
    agents = [
        agent
        for department in organization.departments
        for team in department.teams
        for agent in team.agents
    ]
    models = db.scalars(
        select(LLMModel).where(LLMModel.is_enabled == True, LLMModel.is_available == True)
    ).all()
    if not models:
        return ModelPlanResponse(
            organization_id=organization_id,
            monthly_budget_brl=monthly_budget_brl,
            expected_total_cost_brl=0,
            recommendations=[],
            warnings=["Nenhum modelo LLM habilitado e disponivel foi encontrado."],
        )

    ranked = sorted(models, key=lambda model: (model_tier(model), -model_price_per_1m_brl(model)), reverse=True)
    cheap = sorted(models, key=lambda model: (model_price_per_1m_brl(model), -model_tier(model)))
    token_units = expected_monthly_tokens_per_agent / 1_000_000
    recommendations: list[AgentModelRecommendation] = []

    for agent in agents:
        required_tier, default_tier_name = agent_required_tier(agent)
        if performance_bias == "performance":
            required_tier = min(required_tier + 1, 4)
        elif performance_bias == "economy":
            required_tier = max(required_tier - 1, 1)

        candidates = [model for model in ranked if model_tier(model) >= required_tier] or ranked
        selected = min(candidates, key=model_price_per_1m_brl)
        cost = round(model_price_per_1m_brl(selected) * token_units, 2)
        recommendations.append(
            AgentModelRecommendation(
                agent_id=agent.id,
                agent_name=agent.name,
                role_name=agent.role.name if agent.role else "",
                team_name=agent.team.name if agent.team else "",
                current_model_id=agent.model_id,
                recommended_model_id=selected.id,
                recommended_model_name=f"{selected.provider.name} / {selected.display_name}",
                expected_monthly_cost_brl=cost,
                performance_tier=default_tier_name if performance_bias == "balanced" else performance_bias,
                reason=f"Papel exige tier {required_tier}; escolhido menor custo que atende desempenho esperado.",
            )
        )

    total = round(sum(item.expected_monthly_cost_brl for item in recommendations), 2)
    warnings: list[str] = []
    if total > monthly_budget_brl and cheap:
        downgraded: list[AgentModelRecommendation] = []
        cheapest = cheap[0]
        for item in recommendations:
            required_tier = agent_required_tier(require(db, Agent, item.agent_id, "Agent"))[0]
            keep = required_tier >= 3 and performance_bias != "economy"
            selected = require(db, LLMModel, item.recommended_model_id, "LLM model") if keep and item.recommended_model_id else cheapest
            cost = round(model_price_per_1m_brl(selected) * token_units, 2)
            downgraded.append(
                item.model_copy(
                    update={
                        "recommended_model_id": selected.id,
                        "recommended_model_name": f"{selected.provider.name} / {selected.display_name}",
                        "expected_monthly_cost_brl": cost,
                        "reason": item.reason + (" Mantido premium por criticidade." if keep else " Ajustado para caber no orcamento."),
                    }
                )
            )
        recommendations = downgraded
        total = round(sum(item.expected_monthly_cost_brl for item in recommendations), 2)
        if total > monthly_budget_brl:
            warnings.append("Mesmo usando o modelo mais economico para agentes nao criticos, a estimativa passa do orcamento informado.")

    return ModelPlanResponse(
        organization_id=organization_id,
        monthly_budget_brl=monthly_budget_brl,
        expected_total_cost_brl=total,
        recommendations=recommendations,
        warnings=warnings,
    )


def _find_by_name(items, name: str | None):
    if not name:
        return None
    normalized = name.strip().lower()
    return next((item for item in items if getattr(item, "name", "").strip().lower() == normalized), None)


def _org_context(db: Session, organization: Organization | None) -> str:
    if not organization:
        return "Nenhuma organizacao criada ainda."
    lines = [f"Organizacao: {organization.name} ({organization.id})"]
    for department in organization.departments:
        lines.append(f"Departamento: {department.name} ({department.id})")
        for team in department.teams:
            lines.append(f"  Time: {team.name} ({team.id}) tipo={team.team_type}")
            for agent in team.agents:
                model_name = _agent_model_label(db, agent)
                lines.append(f"    Agente: {agent.name} ({agent.id}) role={agent.role.name if agent.role else ''} modelo={model_name}")
    return "\n".join(lines)


def _models_context(db: Session) -> str:
    models = db.scalars(select(LLMModel).where(LLMModel.is_enabled == True, LLMModel.is_available == True)).all()
    if not models:
        return "Nenhum modelo habilitado."
    return "\n".join(
        f"- {model.provider.name} / {model.display_name} id={model.id} model_name={model.model_name}"
        for model in models
    )


def _platform_top_model_id(db: Session) -> str | None:
    models = db.scalars(
        select(LLMModel).where(LLMModel.is_enabled == True, LLMModel.is_available == True)
    ).all()
    if not models:
        return None
    return sorted(models, key=lambda model: (model_tier(model), -model_price_per_1m_brl(model)), reverse=True)[0].id


def _platform_saved_model_id(db: Session) -> str | None:
    settings = db.get(PlatformSettings, PLATFORM_SETTINGS_KEY)
    if not settings or not settings.manager_model_id:
        return None
    model = db.get(LLMModel, settings.manager_model_id)
    if not model or not model.is_enabled or not model.is_available:
        return None
    return model.id


def _platform_chat_model_id(db: Session, requested_model_id: str | None) -> str | None:
    if requested_model_id:
        model = db.get(LLMModel, requested_model_id)
        if not model or not model.is_enabled or not model.is_available:
            raise HTTPException(status_code=400, detail="Modelo da IA gerente nao esta habilitado ou disponivel.")
        return model.id
    return _platform_saved_model_id(db) or _platform_top_model_id(db)


def _rag_context(db: Session, user_text: str) -> str:
    results = query_repository(db, user_text, None, top_k=5, score_threshold=0.05)
    if not results:
        return "Nenhum contexto RAG relevante encontrado."
    lines = ["Contexto RAG/memoria mais relevante:"]
    for result in results:
        source = result.get("source", "rag")
        text = str(result.get("text", ""))[:900]
        lines.append(f"- [{source} score={result.get('score')}] {text}")
    return "\n".join(lines)


def _mcp_context(db: Session) -> str:
    servers = db.scalars(select(MCPServer).order_by(MCPServer.created_at)).all()
    if not servers:
        return "Nenhum servidor MCP cadastrado."
    lines = ["Servidores MCP cadastrados:"]
    for server in servers:
        lines.append(f"- {server.name} id={server.id} command={server.command} active={server.is_active}")
        for tool in server.tools:
            lines.append(f"  tool={tool.name} id={tool.id} sensitive={tool.is_sensitive} approval={tool.requires_approval}")
    return "\n".join(lines)


def _agent_model_label(db: Session, agent: Agent) -> str:
    if not agent.model_id:
        return "sem modelo"
    model = db.get(LLMModel, agent.model_id)
    if not model:
        return agent.model_id
    return f"{model.provider.name} / {model.display_name} ({model.model_name})"


def _find_agent(db: Session, organization: Organization | None, agent_id: str | None, agent_name: str | None) -> Agent | None:
    if agent_id:
        return db.get(Agent, agent_id)
    if not agent_name:
        return None
    agents = (
        [agent for dept in organization.departments for team in dept.teams for agent in team.agents]
        if organization
        else db.scalars(select(Agent)).all()
    )
    normalized = agent_name.strip().lower()
    return next(
        (
            agent
            for agent in agents
            if agent.name.strip().lower() == normalized
            or normalized in agent.name.strip().lower()
            or (agent.role and normalized in agent.role.name.strip().lower())
        ),
        None,
    )


def _find_team(db: Session, organization: Organization | None, team_id: str | None, team_name: str | None) -> Team | None:
    if team_id:
        return db.get(Team, team_id)
    if not team_name:
        return None
    teams = (
        [team for dept in organization.departments for team in dept.teams]
        if organization
        else db.scalars(select(Team)).all()
    )
    normalized = team_name.strip().lower()
    return next(
        (
            team
            for team in teams
            if team.name.strip().lower() == normalized
            or normalized in team.name.strip().lower()
        ),
        None,
    )


def _thread_for_agent(db: Session, agent: Agent) -> ChatThread:
    thread = db.scalar(
        select(ChatThread)
        .where(ChatThread.target_agent_id == agent.id, ChatThread.thread_type == ChatThreadType.operational)
        .order_by(ChatThread.created_at.desc())
    )
    if thread:
        return thread
    thread = ChatThread(title=f"DM {agent.name}", thread_type=ChatThreadType.operational, target_agent_id=agent.id)
    db.add(thread)
    db.flush()
    return thread


def _thread_for_team(db: Session, team: Team) -> ChatThread:
    thread = db.scalar(
        select(ChatThread)
        .where(ChatThread.target_team_id == team.id, ChatThread.thread_type == ChatThreadType.operational)
        .order_by(ChatThread.created_at.desc())
    )
    if thread:
        return thread
    thread = ChatThread(title=f"#{team.name}", thread_type=ChatThreadType.operational, target_team_id=team.id)
    db.add(thread)
    db.flush()
    return thread


_PLATFORM_CONTEXT = """CONTEXTO DA PLATAFORMA (10KK AI Company OS):
Você opera dentro da plataforma 10KK AI Company OS — um sistema de orquestração de agentes de IA.
- Frontend React 19 + Vite + TailwindCSS em http://localhost:5173
- Backend FastAPI + PostgreSQL + Qdrant + Redis em http://localhost:8000
- Módulos da plataforma: Platform AI (chat orquestradora), Task Board (kanban de tasks),
  Pipelines (software dev: architecture → sprint_planning → development → code_review → qa → devops),
  Organization (departamentos → times → agentes com roles e modelos LLM),
  Chat (DMs e canais de time), Projects (explorador de arquivos + Knowledge Base + Autodoc),
  MCP (servidores de ferramentas), RAG (base de conhecimento semântica),
  Scheduler (jobs e rotinas), Budget (custo por agente), Remote Ops (SSH),
  Cyber, ITIL, QA Browser (análise estrutural — sem acesso real ao browser),
  Human Approval (aprovações manuais), Canvas (grafos de workflow).
- NÃO existe: e-commerce, formulário de contato, página de produtos, newsletter, "Sobre Nós", carrinho.
- Ao executar tasks de QA/teste, analise os módulos REAIS desta plataforma listados acima."""


def _execute_standalone_task(db: Session, task, ws_emit=None) -> str:
    """Calls the assigned agent LLM for a task and saves the result to task.output."""
    from app.pipeline.models import TaskStatus
    agent = db.get(Agent, task.assigned_agent_id) if task.assigned_agent_id else None
    role_name = agent.role.name if agent and agent.role else "Agente"
    agent_name = agent.name if agent else "Agente Genérico"
    model_id = agent.model_id if agent else None

    from app.qa_browser.api_runner import is_qa_task as _is_qa_check
    _is_qa = _is_qa_check(task.task_type, task.title, task.description or "")

    # Unified agent context (platform + KB + MCP + RAG)
    from app.pipeline.agent_context import build_agent_context
    if ws_emit:
        ws_emit({"type": "status", "text": "Carregando contexto do agente..."})
    agent_context = build_agent_context(db, task, agent)

    # MCP tools context
    mcp_section = ""
    try:
        from app.pipeline.mcp_context import get_mcp_context
        mcp_ctx = get_mcp_context(db)
        if mcp_ctx:
            mcp_section = "\n\n---\n" + mcp_ctx
    except Exception:
        pass

    # Real API + browser evidence for QA tasks
    qa_evidence = ""
    if _is_qa:
        try:
            from app.qa_browser.api_runner import format_evidence, run_platform_api_tests
            if ws_emit:
                ws_emit({"type": "status", "text": "Executando testes de API reais..."})
            qa_evidence += "\n\n---\n## EVIDÊNCIA REAL DE TESTES DE API\n\n" + format_evidence(run_platform_api_tests())
        except Exception:
            pass
        try:
            from app.qa_browser.browser_runner import format_browser_evidence, run_frontend_tests
            if ws_emit:
                ws_emit({"type": "status", "text": "Executando testes de browser (Playwright)..."})
            qa_evidence += "\n\n---\n## EVIDÊNCIA REAL DE TESTES DE BROWSER (Playwright)\n\n" + format_browser_evidence(run_frontend_tests())
        except Exception:
            pass

    # Load (or generate) the Roteiro QA from Projects KB
    roteiro_section = ""
    if _is_qa:
        try:
            from app.qa_browser.qa_workflow import fetch_roteiro
            if ws_emit:
                ws_emit({"type": "status", "text": "Carregando Roteiro QA..."})
            roteiro_content = fetch_roteiro(db, task)
            if roteiro_content:
                roteiro_section = "\n\n---\n## ROTEIRO DE TESTES (guia obrigatório)\n\n" + roteiro_content
        except Exception:
            pass

    if _is_qa:
        try:
            from app.qa_browser.qa_workflow import qa_prompt_suffix
            _closing = qa_prompt_suffix(bool(qa_evidence))
        except Exception:
            _closing = "Forneça uma análise completa em Markdown.\nReferencie os módulos REAIS da plataforma."
    else:
        _closing = (
            "Forneça uma resposta completa e estruturada em Markdown. "
            "Inclua análises, conclusões e output concreto.\n"
            "Referencie os módulos e funcionalidades REAIS da plataforma."
        )

    prompt = f"""Você é {agent_name}, com o papel de {role_name}.

{agent_context}

Execute a seguinte task com detalhes e profissionalismo. Sua resposta será a evidência oficial registrada na plataforma.

TÍTULO: {task.title}
TIPO: {task.task_type}
DESCRIÇÃO:
{task.description or 'Sem descrição adicional.'}{qa_evidence}{roteiro_section}

{_closing}"""

    if ws_emit:
        ws_emit({"type": "status", "text": f"Executando task: {task.title}..."})
    try:
        result, _ = call_llm_text(db, prompt, model_id=model_id)
        task.status = TaskStatus.done
        task.completed_at = datetime.utcnow()
    except LLMCallError as exc:
        result = f"Erro ao executar task: {exc}"
        task.status = TaskStatus.failed
        task.error = result
    task.output = result

    # QA post-processing: Human Approval (pass) or ITIL Incidents (fail)
    if _is_qa:
        try:
            from app.qa_browser.qa_workflow import finalize_qa
            finalize_qa(db, task, agent_name, result)
        except Exception as exc:
            logger.warning("QA finalize error: %s", exc)

    if ws_emit:
        ws_emit({"type": "task_completed", "task_id": task.id, "title": task.title, "agent": agent_name})
    return f"[{agent_name}]\n{result}"


def _post_to_agent_chat(db: Session, agent: Agent, content: str) -> str:
    thread = _thread_for_agent(db, agent)
    message = ChatMessage(
        thread_id=thread.id,
        sender_type=ChatMessageSender.user,
        content=f"[Platform AI] {content}",
    )
    db.add(message)
    db.flush()

    _ws.emit({"type": "status", "text": f"Consultando {agent.name}..."})

    organization = (
        agent.team.department.organization
        if agent.team and agent.team.department and agent.team.department.organization
        else None
    )
    org_name = organization.name if organization else "sua organização"
    role_name = agent.role.name if agent.role else "Agente"
    history = db.scalars(
        select(ChatMessage)
        .where(ChatMessage.thread_id == thread.id)
        .order_by(ChatMessage.created_at.desc())
        .limit(20)
    ).all()
    history_text = "\n".join(f"{item.sender_type.value}: {item.content}" for item in reversed(history))
    prompt = f"""Voce e {agent.name}, um agente de IA com o papel de {role_name}.
Voce faz parte da organizacao {org_name}.
A Platform AI, orquestradora mestre, enviou uma mensagem para voce.
Responda de forma profissional, objetiva e focada na sua area de responsabilidade.

Historico recente:
{history_text}

Responda a ultima mensagem."""
    try:
        reply_content, _ = call_llm_text(db, prompt, model_id=agent.model_id)
    except LLMCallError as exc:
        _ws.emit({"type": "status", "text": f"{agent.name} nao respondeu"})
        return f"Mensagem enviada para {agent.name} no chat {thread.title} ({thread.id}), mas a resposta do agente falhou: {str(exc)[:180]}"

    reply = ChatMessage(
        thread_id=thread.id,
        sender_type=ChatMessageSender.agent,
        sender_agent_id=agent.id,
        content=reply_content,
    )
    db.add(reply)
    _ws.emit({"type": "agent_reply", "agent": agent.name, "content": reply_content})
    return f"[{agent.name}]\n{reply_content}"


def _post_to_team_chat(db: Session, team: Team, content: str) -> str:
    thread = _thread_for_team(db, team)
    message = ChatMessage(
        thread_id=thread.id,
        sender_type=ChatMessageSender.user,
        content=f"[Platform AI] {content}",
    )
    db.add(message)
    db.flush()

    _ws.emit({"type": "status", "text": f"Consultando time {team.name}..."})

    agent_names = ", ".join(agent.name for agent in team.agents) or "sem agentes cadastrados"
    prompt = f"""Voce representa a equipe {team.name}.
A Platform AI, orquestradora mestre, enviou uma mensagem para o chat do time.
Agentes do time: {agent_names}.
Responda como equipe operacional profissional, com proximas acoes claras.

Mensagem:
{content}"""
    try:
        reply_content, _ = call_llm_text(db, prompt)
    except LLMCallError as exc:
        _ws.emit({"type": "status", "text": f"Time {team.name} nao respondeu"})
        return f"Mensagem enviada para o time {team.name} no chat {thread.title} ({thread.id}), mas a resposta do time falhou: {str(exc)[:180]}"

    reply = ChatMessage(
        thread_id=thread.id,
        sender_type=ChatMessageSender.agent,
        content=reply_content,
    )
    db.add(reply)
    _ws.emit({"type": "agent_reply", "agent": f"Time {team.name}", "content": reply_content})
    return f"[Time {team.name}]\n{reply_content}"


def _organization_hierarchy_snapshot(organization: Organization) -> dict:
    nodes: list[dict] = []
    edges: list[dict] = []
    x_gap = 320
    y_gap = 130
    row = 0
    org_node_id = f"org-{organization.id}"
    nodes.append(
        {
            "id": org_node_id,
            "type": "default",
            "position": {"x": 40, "y": 260},
            "data": {"label": f"Organizacao: {organization.name}", "kind": "organization", "organization_id": organization.id},
        }
    )
    for dept_index, department in enumerate(organization.departments):
        dept_y = max(row * y_gap, dept_index * y_gap)
        dept_node_id = f"dept-{department.id}"
        nodes.append(
            {
                "id": dept_node_id,
                "type": "default",
                "position": {"x": 40 + x_gap, "y": dept_y},
                "data": {"label": f"Departamento: {department.name}", "kind": "department", "department_id": department.id},
            }
        )
        edges.append({"id": f"edge-{org_node_id}-{dept_node_id}", "source": org_node_id, "target": dept_node_id})
        team_start_row = row
        for team in department.teams:
            team_node_id = f"team-{team.id}"
            team_y = row * y_gap
            nodes.append(
                {
                    "id": team_node_id,
                    "type": "default",
                    "position": {"x": 40 + x_gap * 2, "y": team_y},
                    "data": {"label": f"Time: {team.name}", "kind": "team", "team_id": team.id, "team_type": str(team.team_type)},
                }
            )
            edges.append({"id": f"edge-{dept_node_id}-{team_node_id}", "source": dept_node_id, "target": team_node_id})
            agents = list(team.agents)
            if not agents:
                row += 1
                continue
            for agent_offset, agent in enumerate(agents):
                agent_node_id = f"agent-{agent.id}"
                agent_y = (row + agent_offset) * y_gap
                nodes.append(
                    {
                        "id": agent_node_id,
                        "type": "agent",
                        "position": {"x": 40 + x_gap * 3, "y": agent_y},
                        "data": {
                            "label": f"{agent.name}\n{agent.role.name if agent.role else 'Agente'}",
                            "kind": "agent",
                            "agent_id": agent.id,
                        },
                    }
                )
                edges.append({"id": f"edge-{team_node_id}-{agent_node_id}", "source": team_node_id, "target": agent_node_id})
            row += max(len(agents), 1)
        if row == team_start_row:
            row += 1
    return {"nodes": nodes, "edges": edges}


def _create_hierarchy_graph(db: Session, organization: Organization) -> str:
    name = f"Hierarquia Organizacional da {organization.name}"
    graph = db.scalar(
        select(Graph)
        .where(Graph.organization_id == organization.id, Graph.name == name)
        .order_by(Graph.created_at.desc())
    )
    created = False
    if not graph:
        graph = Graph(name=name, organization_id=organization.id)
        db.add(graph)
        db.flush()
        created = True
    snapshot = _organization_hierarchy_snapshot(organization)
    version_number = (db.scalar(select(GraphVersion.version).where(GraphVersion.graph_id == graph.id).order_by(GraphVersion.version.desc())) or 0) + 1
    graph_version = GraphVersion(graph_id=graph.id, version=version_number, snapshot=snapshot)
    db.add(graph_version)
    db.flush()
    for node in snapshot["nodes"]:
        db.add(WorkflowNode(graph_version_id=graph_version.id, node_key=str(node["id"]), node_type=str(node.get("type", "default")), config=node.get("data", {})))
    for edge in snapshot["edges"]:
        db.add(WorkflowEdge(graph_version_id=graph_version.id, source_node_key=str(edge["source"]), target_node_key=str(edge["target"])))
    return (
        f"Canvas criado: {graph.name} ({graph.id}) com versao v{graph_version.version}, "
        f"{len(snapshot['nodes'])} nos e {len(snapshot['edges'])} conexoes."
        if created
        else f"Canvas atualizado: {graph.name} ({graph.id}) com nova versao v{graph_version.version}, {len(snapshot['nodes'])} nos e {len(snapshot['edges'])} conexoes."
    )


def _platform_canvas_answer(db: Session, organization: Organization | None, user_text: str) -> str | None:
    text = user_text.lower()
    if not any(word in text for word in ["canva", "canvas", "grafo", "workflow"]):
        return None
    if not any(word in text for word in ["hierarquia", "hirarquia", "organograma", "empresa inteira", "toda a empresa"]):
        return None
    if not organization:
        return "Selecione ou crie uma organizacao antes de gerar o canvas de hierarquia."
    result = _create_hierarchy_graph(db, organization)
    return f"Pronto. {result}\nAbra o Agent Canvas; ele agora carrega a ultima versao salva desse canvas."


def _extract_dispatch_content(user_text: str) -> str:
    lowered = user_text.lower()
    markers = [" dizendo que ", " dizendo ", " com a mensagem ", " mensagem: ", " msg: ", ": "]
    for marker in markers:
        index = lowered.find(marker)
        if index >= 0:
            return user_text[index + len(marker):].strip()
    return ""


def _platform_dispatch_answer(db: Session, organization: Organization | None, user_text: str) -> str | None:
    text = user_text.lower()
    if not any(word in text for word in ["manda", "mande", "envia", "envie", "fale", "avise"]):
        return None
    if not any(word in text for word in ["mensagem", "msg", "chat", "agente", "time", "equipe"]):
        return None

    content = _extract_dispatch_content(user_text)
    wants_team = any(word in text for word in ["time", "equipe", "qa", "devops", "seguranca", "segurança", "produto"])
    target_team = None
    target_agent = None

    if wants_team:
        teams = [team for dept in organization.departments for team in dept.teams] if organization else db.scalars(select(Team)).all()
        target_team = next((team for team in teams if team.name.lower() in text), None)
        if not target_team:
            target_team = next(
                (
                    team
                    for team in teams
                    if any(piece and len(piece) > 2 and piece in text for piece in [team.team_type.lower(), *team.name.lower().split()])
                ),
                None,
            )
    if not target_team:
        agents = [agent for dept in organization.departments for team in dept.teams for agent in team.agents] if organization else db.scalars(select(Agent)).all()
        target_agent = next(
            (
                agent
                for agent in agents
                if agent.name.lower() in text
                or (agent.role and agent.role.name.lower() in text)
                or any(piece and len(piece) > 2 and piece in text for piece in agent.name.lower().split())
                or (agent.role and any(piece and len(piece) > 2 and piece in text for piece in agent.role.name.lower().split()))
            ),
            None,
        )

    if not target_team and not target_agent:
        return None
    if not content:
        target = target_team.name if target_team else target_agent.name
        return f"Consigo sim. Qual mensagem voce quer que eu envie para {target}?"
    if target_team:
        return _post_to_team_chat(db, target_team, content)
    return _post_to_agent_chat(db, target_agent, content)


_GREETING_WORDS = {"ola", "olá", "oi", "hello", "hi", "hey", "bom dia", "boa tarde", "boa noite", "e ai", "eai", "tudo bem", "tudo bom", "como vai", "como voce esta", "como você está"}

def _platform_state_answer(db: Session, organization: Organization | None, user_text: str) -> str | None:
    text = user_text.lower().strip().rstrip("!?.")
    if text in _GREETING_WORDS or any(text.startswith(g) for g in _GREETING_WORDS):
        org_name = organization.name if organization else "sua organização"
        return (
            f"Olá! Sou a IA gerente da plataforma **10KK AI Company OS**, responsável por orquestrar todos os agentes e departamentos de **{org_name}**.\n\n"
            "Posso ajudá-lo a:\n"
            "- Criar e gerenciar departamentos, times e agentes\n"
            "- Executar pipelines de software (arquitetura → desenvolvimento → QA → DevOps)\n"
            "- Delegar tasks e consultar agentes especializados\n"
            "- Configurar modelos de IA, MCP, RAG e muito mais\n\n"
            "Como posso ajudá-lo hoje?"
        )
    if any(fragment in text for fragment in ["qual modelo voce usa", "que modelo voce usa", "seu modelo", "modelo da platform", "modelo do manager"]):
        model_id = _platform_saved_model_id(db) or _platform_top_model_id(db)
        if not model_id:
            return "Eu ainda nao tenho um modelo dedicado porque nao ha modelos habilitados no registry."
        model = db.get(LLMModel, model_id)
        return (
            "Eu uso o modelo salvo para a IA gerente; se nao houver um salvo, uso o melhor modelo habilitado disponivel no registry.\n"
            f"Modelo atual da orquestradora mestre: {model.provider.name} / {model.display_name} ({model.model_name}) id={model.id}."
        )
    if any(fragment in text for fragment in ["mais forte", "melhor modelo", "modelo mais forte", "mais poderoso", "top 1", "top1"]):
        model_id = _platform_top_model_id(db)
        if not model_id:
            return "Nao encontrei nenhum modelo habilitado e disponivel para ranquear."
        model = db.get(LLMModel, model_id)
        return (
            "Pelo ranking interno da plataforma, o modelo mais forte cadastrado e habilitado agora e:\n"
            f"- {model.provider.name} / {model.display_name} ({model.model_name}) id={model.id}\n\n"
            "Esse ranking prioriza familia/capacidade do modelo e usa custo apenas como desempate."
        )
    wants_provider = any(word in text for word in ["provider", "provedor", "provedores"])
    wants_model = any(word in text for word in ["modelo", "modelos", "llm"])
    wants_team = any(word in text for word in ["equipe", "equipes", "time", "times"])
    wants_agent = any(word in text for word in ["agente", "agentes"])

    if wants_provider:
        providers = db.scalars(select(LLMModel).order_by(LLMModel.provider_id)).all()
        grouped: dict[str, list[str]] = {}
        for model in providers:
            grouped.setdefault(model.provider.name, []).append(
                f"{model.display_name} ({model.model_name}) - {'default' if model.is_default else 'enabled' if model.is_enabled else 'disabled'}"
            )
        if not grouped:
            return "Voce ainda nao tem provedores/modelos cadastrados."
        lines = ["Provedores cadastrados e modelos disponiveis:"]
        for provider, models in grouped.items():
            lines.append(f"\n{provider}:")
            lines.extend(f"- {model}" for model in models)
        return "\n".join(lines)

    if wants_model and wants_agent and organization:
        lines = ["Modelos por agente:"]
        for department in organization.departments:
            for team in department.teams:
                for agent in team.agents:
                    lines.append(f"- {agent.name} ({team.name} / {agent.role.name if agent.role else 'sem role'}): {_agent_model_label(db, agent)}")
        return "\n".join(lines) if len(lines) > 1 else "Nao encontrei agentes nessa organizacao."

    if wants_model:
        models = db.scalars(select(LLMModel).order_by(LLMModel.created_at)).all()
        if not models:
            return "Voce ainda nao tem modelos cadastrados."
        lines = ["Modelos cadastrados:"]
        for model in models:
            status = []
            if model.is_default:
                status.append("default")
            if model.is_enabled:
                status.append("enabled")
            if model.is_available:
                status.append("available")
            lines.append(f"- {model.provider.name} / {model.display_name} ({model.model_name}) id={model.id} [{', '.join(status)}]")
        return "\n".join(lines)

    if wants_team and organization:
        lines = [f"Equipes da organizacao {organization.name}:"]
        for department in organization.departments:
            lines.append(f"\n{department.name}:")
            for team in department.teams:
                agent_names = ", ".join(agent.name for agent in team.agents) or "sem agentes"
                lines.append(f"- {team.name} ({team.team_type}): {agent_names}")
        return "\n".join(lines)

    return None


def _execute_platform_action(db: Session, organization: Organization | None, action: dict) -> str:
    kind = str(action.get("type", "")).strip()
    params = action.get("params") or {}
    if not isinstance(params, dict):
        return f"{kind}: parametros invalidos."

    if kind == "list_departments":
        from app.organization.models import Department
        depts = db.query(Department).all()
        if not depts:
            return "Nenhum departamento cadastrado."
        return "Departamentos:\n" + "\n".join(f"- {d.id[:8]}: {d.name}" for d in depts)

    if kind == "list_teams":
        from app.organization.models import Team
        teams = db.query(Team).all()
        if not teams:
            return "Nenhum time cadastrado."
        return "Times:\n" + "\n".join(f"- {t.id[:8]}: {t.name} (tipo: {t.team_type})" for t in teams)

    if kind == "list_agents":
        from app.organization.models import Agent
        agents = db.query(Agent).all()
        if not agents:
            return "Nenhum agente cadastrado."
        return "Agentes:\n" + "\n".join(f"- {a.id[:8]}: {a.name} ({a.role.name if a.role else 'sem role'})" for a in agents)

    if kind == "list_connected_agents":
        connected = list_connected_agent_sockets()
        if not connected:
            return "Nenhum agente instalavel conectado no momento."
        return "Agentes conectados:\n" + "\n".join(f"- {a['id']}: {a.get('os','?')} v{a.get('version','?')}" for a in connected)

    if kind == "send_agent_command":
        agent_id = str(params.get("agent_id") or "").strip()
        action = str(params.get("action") or "shell").strip()
        command = str(params.get("command") or "").strip()
        if not agent_id or not command:
            return "send_agent_command: agent_id e command obrigatorios."
        cmd = {"action": action, "command": command, "requestId": str(_uuid.uuid4())[:8]}
        ok = send_agent_command_to_socket(agent_id, cmd)
        return f"Comando enviado para agente {agent_id}: {command}" if ok else f"Agente {agent_id} nao esta conectado."

    if kind == "list_tickets":
        from app.pipeline.models import PipelineTask
        status_filter = str(params.get("status") or "").strip()
        q = db.query(PipelineTask)
        if status_filter:
            q = q.filter(PipelineTask.status == status_filter)
        tickets = q.order_by(PipelineTask.created_at.desc()).limit(20).all()
        if not tickets:
            return "Nenhum ticket encontrado."
        lines = []
        for t in tickets:
            lines.append(f"- {t.id[:8]}: [{t.status}] {t.title[:80]}")
        return f"Tickets ({len(tickets)}):\n" + "\n".join(lines)

    if kind == "get_ticket_status":
        from app.pipeline.models import PipelineTask, TicketStep
        ticket_id = str(params.get("ticket_id") or "").strip()
        ticket_title = str(params.get("ticket_title") or "").strip()
        ticket = None
        if ticket_id:
            ticket = db.get(PipelineTask, ticket_id)
        if not ticket and ticket_title:
            ticket = db.query(PipelineTask).filter(PipelineTask.title.ilike(f"%{ticket_title}%")).first()
        if not ticket:
            # try last created
            ticket = db.query(PipelineTask).order_by(PipelineTask.created_at.desc()).first()
        if not ticket:
            return "Nenhum ticket encontrado."

        steps = db.query(TicketStep).filter(TicketStep.ticket_id == ticket.id).order_by(TicketStep.step_order).all()
        step_lines = []
        for s in steps:
            status_icon = {"pending": "⏳", "in_progress": "🔄", "completed": "✅", "failed": "❌", "skipped": "⏭️"}.get(str(s.status), "❓")
            step_lines.append(f"  {status_icon} {s.title} [{s.status}]")

        return (
            f"Ticket {ticket.id[:8]}\n"
            f"Titulo: {ticket.title}\n"
            f"Status: {ticket.status}\n"
            f"Prioridade: {ticket.priority or 'N/A'}\n"
            f"Agente: {ticket.assigned_agent_id[:8] if ticket.assigned_agent_id else 'Nao atribuido'}\n"
            f"Criado: {ticket.created_at}\n"
            f"Passos ({len(steps)}):\n" + ("\n".join(step_lines) if step_lines else "  Nenhum passo registrado")
        )

    if kind == "create_department":
        org = organization or db.scalars(select(Organization).order_by(Organization.created_at)).first()
        if not org:
            return "create_department: nenhuma organizacao disponivel."
        name = str(params.get("name") or "").strip()
        if not name:
            return "create_department: nome ausente."
        existing = _find_by_name(org.departments, name)
        if existing:
            return f"Departamento ja existia: {existing.name}."
        dept = Department(
            organization_id=org.id,
            name=name,
            mission=str(params.get("mission") or ""),
            description=str(params.get("description") or ""),
        )
        db.add(dept)
        db.flush()
        return f"Departamento criado: {dept.name}."

    if kind == "create_team":
        org = organization
        if not org:
            return "create_team: selecione uma organizacao."
        dept = db.get(Department, params.get("department_id")) or _find_by_name(org.departments, params.get("department_name"))
        if not dept:
            return "create_team: departamento nao encontrado."
        name = str(params.get("name") or "").strip()
        if not name:
            return "create_team: nome ausente."
        existing = _find_by_name(dept.teams, name)
        if existing:
            return f"Time ja existia: {existing.name}."
        team = Team(
            department_id=dept.id,
            name=name,
            objective=str(params.get("objective") or ""),
            team_type=str(params.get("team_type") or "operations"),
        )
        db.add(team)
        db.flush()
        return f"Time criado: {team.name}."

    if kind == "create_role":
        org = organization
        if not org:
            return "create_role: selecione uma organizacao."
        name = str(params.get("name") or "").strip()
        if not name:
            return "create_role: nome ausente."
        existing = _find_by_name(org.roles, name)
        if existing:
            return f"Role ja existia: {existing.name}."
        role = Role(organization_id=org.id, name=name, description=str(params.get("description") or ""))
        db.add(role)
        db.flush()
        return f"Role criada: {role.name}."

    if kind == "create_agent":
        org = organization
        if not org:
            return "create_agent: selecione uma organizacao."
        teams = [team for dept in org.departments for team in dept.teams]
        team = db.get(Team, params.get("team_id")) or _find_by_name(teams, params.get("team_name"))
        if not team:
            return "create_agent: time nao encontrado."
        role = db.get(Role, params.get("role_id")) or _find_by_name(org.roles, params.get("role_name"))
        if not role:
            role_name = str(params.get("role_name") or params.get("name") or "Agent Role")
            role = Role(organization_id=org.id, name=role_name)
            db.add(role)
            db.flush()
        model = db.get(LLMModel, params.get("model_id")) if params.get("model_id") else None
        name = str(params.get("name") or role.name).strip()
        agent = Agent(
            team_id=team.id,
            role_id=role.id,
            model_id=model.id if model else None,
            name=name,
            initial_prompt=str(params.get("initial_prompt") or ""),
        )
        db.add(agent)
        db.flush()
        return f"Agente criado: {agent.name} no time {team.name}."

    if kind == "set_agent_model":
        org = organization
        agents = [agent for dept in org.departments for team in dept.teams for agent in team.agents] if org else db.scalars(select(Agent)).all()
        agent = db.get(Agent, params.get("agent_id")) or _find_by_name(agents, params.get("agent_name"))
        model = db.get(LLMModel, params.get("model_id")) if params.get("model_id") else None
        if not agent or not model:
            return "set_agent_model: agente ou modelo nao encontrado."
        agent.model_id = model.id
        return f"Modelo de {agent.name} alterado para {model.provider.name} / {model.display_name}."

    if kind == "send_message_to_agent":
        content = str(params.get("content") or params.get("message") or "").strip()
        if not content:
            return "send_message_to_agent: conteudo da mensagem ausente."
        agent = _find_agent(db, organization, params.get("agent_id"), params.get("agent_name"))
        if not agent:
            return "send_message_to_agent: agente nao encontrado."
        return _post_to_agent_chat(db, agent, content)

    if kind == "send_message_to_team":
        content = str(params.get("content") or params.get("message") or "").strip()
        if not content:
            return "send_message_to_team: conteudo da mensagem ausente."
        team = _find_team(db, organization, params.get("team_id"), params.get("team_name"))
        if not team:
            return "send_message_to_team: time nao encontrado."
        return _post_to_team_chat(db, team, content)

    if kind == "apply_model_plan":
        if not organization:
            return "apply_model_plan: selecione uma organizacao."
        plan = build_model_plan(
            db,
            organization.id,
            float(params.get("monthly_budget_brl") or 50),
            int(params.get("expected_monthly_tokens_per_agent") or 500000),
            str(params.get("performance_bias") or "balanced"),
        )
        for item in plan.recommendations:
            if item.recommended_model_id:
                db.get(Agent, item.agent_id).model_id = item.recommended_model_id
        return f"Plano de modelos aplicado: custo estimado R$ {plan.expected_total_cost_brl:.2f}/mes."

    if kind == "create_graph":
        if not organization:
            return "create_graph: selecione uma organizacao."
        graph = Graph(name=str(params.get("name") or "Workflow"), organization_id=organization.id)
        db.add(graph)
        db.flush()
        return f"Canvas/workflow criado: {graph.name} ({graph.id})."

    if kind == "create_graph_version":
        graph = db.get(Graph, params.get("graph_id"))
        if not graph:
            return "create_graph_version: graph_id nao encontrado."
        snapshot = params.get("snapshot") if isinstance(params.get("snapshot"), dict) else {"nodes": [], "edges": []}
        if params.get("hierarchy") is True:
            org = organization or db.get(Organization, graph.organization_id)
            if org:
                snapshot = _organization_hierarchy_snapshot(org)
        version_number = (db.scalar(select(GraphVersion.version).where(GraphVersion.graph_id == graph.id).order_by(GraphVersion.version.desc())) or 0) + 1
        graph_version = GraphVersion(graph_id=graph.id, version=version_number, snapshot=snapshot)
        db.add(graph_version)
        db.flush()
        for node in snapshot.get("nodes", []):
            db.add(WorkflowNode(graph_version_id=graph_version.id, node_key=str(node.get("id")), node_type=str(node.get("type", "agent")), config=node.get("data", {})))
        for edge in snapshot.get("edges", []):
            db.add(WorkflowEdge(graph_version_id=graph_version.id, source_node_key=str(edge.get("source")), target_node_key=str(edge.get("target"))))
        return f"Versao de canvas criada: {graph.name} v{graph_version.version}."

    if kind == "create_scheduled_job":
        job = ScheduledJob(
            name=str(params.get("name") or "Job"),
            description=str(params.get("description") or ""),
            cron_expression=params.get("cron_expression"),
            interval_seconds=params.get("interval_seconds"),
            graph_version_id=params.get("graph_version_id"),
            agent_id=params.get("agent_id"),
        )
        if job.interval_seconds:
            job.next_run_at = datetime.utcnow() + timedelta(seconds=job.interval_seconds)
        db.add(job)
        db.flush()
        return f"Job criado: {job.name}."

    if kind == "create_agent_routine":
        agent = db.get(Agent, params.get("agent_id"))
        if not agent:
            return "create_agent_routine: agent_id nao encontrado."
        routine = AgentRoutine(
            agent_id=agent.id,
            name=str(params.get("name") or "Rotina"),
            description=str(params.get("description") or ""),
            schedule_expression=str(params.get("schedule_expression") or "daily"),
            task_prompt=str(params.get("task_prompt") or ""),
        )
        db.add(routine)
        db.flush()
        return f"Rotina criada para {agent.name}: {routine.name}."

    if kind == "create_monitor":
        from app.monitors.models import Monitor
        import json
        name = str(params.get("name") or "Monitor DevOps")
        log_source = str(params.get("log_source") or "docker")
        interval_seconds = int(params.get("interval_seconds") or 60)
        
        container = str(params.get("container") or "")
        command = str(params.get("command") or "")
        host_id = str(params.get("host_id") or "")
        team_id = str(params.get("alert_team_id") or "")
        
        config = {}
        if container: config["container"] = container
        if command: config["command"] = command
        if host_id: config["host_id"] = host_id
        
        monitor = Monitor(
            name=name,
            log_source=log_source,
            interval_seconds=interval_seconds,
            alert_team_id=team_id if team_id else None,
            connection_config=json.dumps(config)
        )
        db.add(monitor)
        db.flush()
        return f"Monitor '{name}' criado com sucesso para rodar a cada {interval_seconds}s."

    if kind == "create_remote_host":
        host = RemoteHost(
            name=str(params.get("name") or params.get("host") or "host"),
            host=str(params.get("host") or ""),
            port=int(params.get("port") or 22),
            username=str(params.get("username") or ""),
            ssh_key_path=params.get("ssh_key_path"),
            is_active=bool(params.get("is_active", True)),
        )
        if not host.host or not host.username:
            return "create_remote_host: host e username sao obrigatorios."
        db.add(host)
        db.flush()
        return f"Host remoto conectado/cadastrado: {host.name} ({host.host})."

    if kind == "list_remote_hosts":
        hosts = db.query(RemoteHost).all()
        if not hosts:
            return "Nenhum host remoto cadastrado."
        return "Hosts remotos:\n" + "\n".join(f"- {h.id[:8]}: {h.name} ({h.host}:{h.port}) {'ativo' if h.is_active else 'inativo'}" for h in hosts)

    if kind == "run_remote_command":
        host_id = str(params.get("host_id") or "").strip()
        command = str(params.get("command") or "").strip()
        if not command:
            return "run_remote_command: comando obrigatorio."

        host = None
        if host_id:
            host = db.get(RemoteHost, host_id)
        if not host:
            host_name = str(params.get("host_name") or "").strip()
            if host_name:
                host = db.query(RemoteHost).filter(RemoteHost.name.ilike(f"%{host_name}%")).first()
        if not host:
            host = db.query(RemoteHost).filter(RemoteHost.is_active == True).first()
        if not host:
            return "run_remote_command: nenhum host remoto encontrado. Cadastre um host primeiro com create_remote_host."

        import asyncio as _asyncio
        from app.remote_ops.ssh_manager import get_executor
        executor = get_executor()
        try:
            result = _asyncio.run(executor.execute_command(host, command, timeout=30))
            output = result.stdout[:5000] if result.stdout else ""
            error_out = result.stderr[:1000] if result.stderr else ""
            status = "SUCESSO" if result.exit_code == 0 else f"FALHA (exit={result.exit_code})"
            summary = f"[{host.name}] {status}\n\nComando: {command}\n\n"
            if output:
                summary += f"SAIDA:\n{output}\n"
            if error_out:
                summary += f"STDERR:\n{error_out}"
            return summary
        except Exception as exc:
            return f"run_remote_command: erro ao executar - {exc}"

    if kind == "list_remote_files":
        host_id = str(params.get("host_id") or "").strip()
        project_id = str(params.get("project_id") or "default").strip()
        path = str(params.get("path") or "").strip()
        host = db.get(RemoteHost, host_id)
        if not host:
            return "list_remote_files: host_id nao encontrado. Use list_remote_hosts primeiro."
        from app.remote_ops.rmm import RMMFileManager
        fm = RMMFileManager()
        import asyncio as _asyncio
        try:
            entries = _asyncio.run(fm.list_files(host, project_id, path))
            if not entries:
                return f"list_remote_files: diretorio vazio ou nao encontrado (project={project_id}, path={path})."
            lines = []
            for e in entries:
                prefix = "[DIR] " if e.is_dir else "[FILE]"
                lines.append(f"{prefix} {e.name} (size={e.size})")
            return f"Arquivos em {host.name}/{project_id}{'/' + path if path else ''}:\n" + "\n".join(lines)
        except Exception as exc:
            return f"list_remote_files: erro - {exc}"

    if kind == "read_remote_file":
        host_id = str(params.get("host_id") or "").strip()
        project_id = str(params.get("project_id") or "default").strip()
        path = str(params.get("path") or "").strip()
        if not path:
            return "read_remote_file: path obrigatorio."
        host = db.get(RemoteHost, host_id)
        if not host:
            return "read_remote_file: host_id nao encontrado."
        from app.remote_ops.rmm import RMMFileManager
        fm = RMMFileManager()
        import asyncio as _asyncio
        try:
            content = _asyncio.run(fm.read_file(host, project_id, path))
            return f"Conteudo de {path} em {host.name}:\n\n{content[:5000]}"
        except Exception as exc:
            return f"read_remote_file: erro - {exc}"

    if kind == "write_remote_file":
        host_id = str(params.get("host_id") or "").strip()
        project_id = str(params.get("project_id") or "default").strip()
        path = str(params.get("path") or "").strip()
        content = str(params.get("content") or "").strip()
        if not path:
            return "write_remote_file: path obrigatorio."
        if not content:
            return "write_remote_file: content obrigatorio."
        host = db.get(RemoteHost, host_id)
        if not host:
            return "write_remote_file: host_id nao encontrado."
        from app.remote_ops.rmm import RMMFileManager
        fm = RMMFileManager()
        import asyncio as _asyncio
        try:
            saved = _asyncio.run(fm.write_file(host, project_id, path, content))
            return f"Arquivo escrito em {host.name}: {saved}"
        except Exception as exc:
            return f"write_remote_file: erro - {exc}"

    if kind == "run_remote_script":
        host_id = str(params.get("host_id") or "").strip()
        script_content = str(params.get("script_content") or params.get("content") or "").strip()
        timeout = int(params.get("timeout") or 60)
        if not script_content:
            return "run_remote_script: script_content obrigatorio."
        host = db.get(RemoteHost, host_id)
        if not host:
            return "run_remote_script: host_id nao encontrado."
        from app.remote_ops.rmm import RMMScriptRunner
        runner = RMMScriptRunner()
        import asyncio as _asyncio
        try:
            result = _asyncio.run(runner.run_script(host, script_content, timeout=timeout))
            status = "SUCESSO" if result.exit_code == 0 else f"FALHA (exit={result.exit_code})"
            summary = f"[{host.name}] Script {status}"
            if result.timed_out:
                summary += " (TIMEOUT)"
            summary += f"\n\nSTDOUT:\n{result.stdout[:4000]}"
            if result.stderr:
                summary += f"\n\nSTDERR:\n{result.stderr[:1000]}"
            return summary
        except Exception as exc:
            return f"run_remote_script: erro - {exc}"

    if kind == "create_mcp_server":
        name = str(params.get("name") or "").strip()
        command = str(params.get("command") or "").strip()
        if not name or not command:
            return "create_mcp_server: name e command sao obrigatorios."
        server = MCPServer(
            name=name,
            command=command,
            args=params.get("args") if isinstance(params.get("args"), list) else [],
            env=params.get("env") if isinstance(params.get("env"), dict) else {},
            is_active=bool(params.get("is_active", True)),
        )
        db.add(server)
        db.flush()
        return f"Servidor MCP cadastrado: {server.name}."

    if kind == "create_mcp_tool":
        server = db.get(MCPServer, params.get("server_id"))
        if not server:
            return "create_mcp_tool: server_id nao encontrado."
        name = str(params.get("name") or "").strip()
        if not name:
            return "create_mcp_tool: nome ausente."
        tool = MCPTool(
            server_id=server.id,
            name=name,
            description=str(params.get("description") or ""),
            input_schema=params.get("input_schema") if isinstance(params.get("input_schema"), dict) else {},
            is_sensitive=bool(params.get("is_sensitive", False)),
            requires_approval=bool(params.get("requires_approval", False)),
            is_active=bool(params.get("is_active", True)),
        )
        db.add(tool)
        db.flush()
        return f"Tool MCP cadastrada: {server.name}/{tool.name}."

    if kind == "grant_mcp_permission":
        tool = db.get(MCPTool, params.get("tool_id"))
        if not tool:
            return "grant_mcp_permission: tool_id nao encontrado."
        level = str(params.get("permission_level") or "read_only")
        if level not in {item.value for item in MCPPermissionLevel}:
            level = "read_only"
        permission = MCPToolPermission(
            tool_id=tool.id,
            agent_id=params.get("agent_id"),
            permission_level=MCPPermissionLevel(level),
            granted_by="platform-ai",
        )
        db.add(permission)
        db.flush()
        return f"Permissao MCP concedida: {tool.name} -> {level}."

    if kind == "create_pipeline_run":
        title = str(params.get("title") or params.get("description") or "Pipeline").strip()
        description = str(params.get("description") or title).strip()
        pipeline_type = str(params.get("pipeline_type") or "software")
        org = organization or db.scalars(select(Organization).order_by(Organization.created_at)).first()
        run = PipelineRun(
            title=title,
            description=description,
            pipeline_type=pipeline_type,
            organization_id=org.id if org else None,
        )
        db.add(run)
        db.flush()
        if pipeline_type == "software":
            for i, stage_type in enumerate(SOFTWARE_PIPELINE_STAGES):
                db.add(PipelineStage(run_id=run.id, stage_type=stage_type.value, stage_order=str(i).zfill(3)))
            db.flush()
        first_stage = db.scalar(
            select(PipelineStage).where(PipelineStage.run_id == run.id).order_by(PipelineStage.stage_order)
        )
        if first_stage:
            first_stage.status = PipelineStatus.running
            run.current_stage = first_stage.stage_type
        run.status = PipelineStatus.running
        _ws.emit({"type": "pipeline_created", "run_id": run.id, "title": title, "stage": run.current_stage})
        return f"Pipeline criado: '{title}' ({run.id}). Etapa atual: {STAGE_LABELS.get(run.current_stage, run.current_stage)}."

    if kind == "create_agent_session":
        topic = str(params.get("topic") or "Sessao de trabalho").strip()
        goal = str(params.get("goal") or topic).strip()
        context = str(params.get("context") or "")
        agent_names: list[str] = params.get("agent_names") or []
        pipeline_stage_id = params.get("pipeline_stage_id")
        # Support pipeline_run_id as shortcut — auto-find the currently running stage
        # Accepts "last" to mean the most-recently-created running pipeline
        run_id_hint = str(params.get("pipeline_run_id") or "").strip()
        if not pipeline_stage_id and run_id_hint:
            if run_id_hint == "last":
                latest_run = db.scalar(
                    select(PipelineRun).where(PipelineRun.status == PipelineStatus.running)
                    .order_by(PipelineRun.created_at.desc())
                )
                run_id_hint = latest_run.id if latest_run else ""
            if run_id_hint:
                active = db.scalar(
                    select(PipelineStage).where(
                        PipelineStage.run_id == run_id_hint,
                        PipelineStage.status == PipelineStatus.running,
                    )
                )
                if active:
                    pipeline_stage_id = active.id
        max_rounds = int(params.get("max_rounds") or 4)
        org = organization or db.scalars(select(Organization).order_by(Organization.created_at)).first()
        all_agents = (
            [agent for dept in org.departments for team in dept.teams for agent in team.agents]
            if org else db.scalars(select(Agent)).all()
        )
        participants: list[Agent] = []
        for name in agent_names:
            normalized = name.strip().lower()
            found = next(
                (a for a in all_agents if
                 a.name.strip().lower() == normalized
                 or normalized in a.name.strip().lower()
                 or (a.role and normalized in a.role.name.strip().lower())),
                None,
            )
            if found:
                participants.append(found)
        if not participants:
            return f"create_agent_session: nenhum agente encontrado para {agent_names}. Verifique os nomes."

        # Create ticket for async delegation
        ticket = PipelineTask(
            title=f"[Delegacao] {topic}",
            description=f"Goal: {goal}\nContext: {context}",
            task_type="agent_delegation",
            task_origin="platform_ai",
            status=TaskStatus.assigned,
            requester_name="Platform AI",
        )
        db.add(ticket)
        db.flush()

        # Create steps for each agent
        for i, agent in enumerate(participants):
            step = TicketStep(
                ticket_id=ticket.id,
                step_order=str(i + 1).zfill(3),
                title=f"[{agent.name}] {topic[:80]}",
                description=f"Agente {agent.name} ({agent.role.name if agent.role else 'sem role'}): {goal}",
                assigned_agent_id=agent.id,
                status=StepStatus.in_progress,
                started_at=datetime.now(timezone.utc),
            )
            db.add(step)
        db.flush()

        agent_names_str = ", ".join(a.name for a in participants)
        evidence = [{
            "step": "assigned",
            "author": "Platform AI",
            "author_type": "system",
            "content": f"Tarefa delegada para: {agent_names_str}. Ticket criado e agentes instruidos.",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }]
        ticket.evidence_log = evidence
        db.flush()

        _ws.emit({"type": "ticket_created", "task_id": ticket.id, "title": ticket.title})

        return (
            f"[{agent_names_str}]\n\n"
            f"Os agentes foram instruidos para: {topic}\n"
            f"Ticket {ticket.id[:8]} criado no kanban com {len(participants)} passo(s) em execucao.\n"
            f"Aguarde a conclusao de cada agente - eles processarao em paralelo via Task Runner."
        )

    if kind == "advance_pipeline":
        run_id = str(params.get("run_id") or "")
        result_summary = str(params.get("result_summary") or "")
        approved = bool(params.get("approved", True))
        run = db.get(PipelineRun, run_id)
        if not run:
            return f"advance_pipeline: pipeline {run_id} nao encontrado."
        current = db.scalar(
            select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.status == PipelineStatus.running)
        )
        if current:
            current.status = PipelineStatus.completed if approved else PipelineStatus.failed
            current.result_summary = result_summary
            from datetime import datetime as _dt
            current.completed_at = _dt.utcnow()
            run.accumulated_context = (run.accumulated_context or "") + f"\n\n[{STAGE_LABELS.get(current.stage_type, current.stage_type)}]\n{result_summary}"
        if not approved:
            run.status = PipelineStatus.failed
            _ws.emit({"type": "pipeline_failed", "run_id": run.id, "stage": current.stage_type if current else None})
            return f"Pipeline '{run.title}' marcado como falho."
        next_stage = db.scalar(
            select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.status == PipelineStatus.pending).order_by(PipelineStage.stage_order.nullslast(), PipelineStage.created_at)
        )
        if next_stage:
            next_stage.status = PipelineStatus.running
            run.current_stage = next_stage.stage_type
            run.status = PipelineStatus.running
            label = STAGE_LABELS.get(next_stage.stage_type, next_stage.stage_type)
            _ws.emit({"type": "pipeline_stage", "run_id": run.id, "stage": next_stage.stage_type, "label": label})
            return f"Pipeline '{run.title}' avancou para: {label}."
        else:
            run.status = PipelineStatus.completed
            run.current_stage = None
            _ws.emit({"type": "pipeline_completed", "run_id": run.id, "title": run.title})
            return f"Pipeline '{run.title}' CONCLUIDO com sucesso!"

    if kind == "create_pipeline_task":
        run_id = str(params.get("run_id") or "")
        run = db.get(PipelineRun, run_id)
        if not run:
            return f"create_pipeline_task: pipeline {run_id} nao encontrado."
        stage = db.scalar(
            select(PipelineStage).where(PipelineStage.run_id == run.id, PipelineStage.status == PipelineStatus.running)
        )
        if not stage:
            return f"create_pipeline_task: nenhum stage ativo no pipeline {run_id}."
        title = str(params.get("title") or "Task").strip()
        description = str(params.get("description") or "")
        team_name = str(params.get("team_name") or "")
        org = organization or db.scalars(select(Organization).order_by(Organization.created_at)).first()
        team = None
        if team_name and org:
            teams = [t for dept in org.departments for t in dept.teams]
            team = next((t for t in teams if team_name.lower() in t.name.lower()), None)
        task = PipelineTask(
            stage_id=stage.id,
            run_id=run.id,
            title=title,
            description=description,
            task_type=str(params.get("task_type") or "feature"),
            assigned_team_id=team.id if team else None,
        )
        db.add(task)
        db.flush()
        # Auto-assign an agent from the active stage's team type
        from app.organization.models import Team as OrgTeam
        _STAGE_TEAM_TYPE_MAP = {
            "architecture": "architecture", "arch_review": "architecture",
            "sprint_planning": "product", "development": "development",
            "code_review": "development", "qa": "qa",
            "devops": "operations", "itil_fix": "operations",
        }
        if not task.assigned_agent_id and stage:
            t_type = _STAGE_TEAM_TYPE_MAP.get(stage.stage_type)
            if t_type:
                candidate_teams = db.scalars(select(OrgTeam).where(OrgTeam.team_type == t_type)).all()
                all_agents_list = [a for t in candidate_teams for a in t.agents]
                if all_agents_list:
                    auto_agent = all_agents_list[0]
                    task.assigned_agent_id = auto_agent.id
                    task.assigned_team_id = auto_agent.team_id
                    task.status = TaskStatus.claimed
        db.flush()
        _ws.emit({"type": "task_created", "run_id": run.id, "task": title, "team": team.name if team else None})
        return f"Task criada no pipeline '{run.title}': {title}" + (f" → {team.name}" if team else "") + (f" → agente: {task.assigned_agent_id[:8] if task.assigned_agent_id else 'nenhum'}" ) + "."

    if kind == "delete_pipeline_run":
        run_id = str(params.get("run_id") or "")
        run = db.get(PipelineRun, run_id)
        if not run:
            return f"delete_pipeline_run: pipeline {run_id} não encontrado."
        title = run.title
        stage_ids = [s.id for s in db.scalars(select(PipelineStage).where(PipelineStage.run_id == run_id)).all()]
        if stage_ids:
            from sqlalchemy import text as _text
            db.execute(_text("UPDATE agent_sessions SET pipeline_stage_id = NULL WHERE pipeline_stage_id = ANY(:ids)"), {"ids": stage_ids})
        db.delete(run)
        db.flush()
        return f"Pipeline '{title}' excluído."

    if kind == "delete_all_pipelines":
        stage_ids = db.scalars(select(PipelineStage.id)).all()
        if stage_ids:
            from sqlalchemy import text as _text
            db.execute(_text("UPDATE agent_sessions SET pipeline_stage_id = NULL WHERE pipeline_stage_id = ANY(:ids)"), {"ids": list(stage_ids)})
        runs = db.scalars(select(PipelineRun)).all()
        count = len(runs)
        for r in runs:
            db.delete(r)
        db.flush()
        return f"{count} pipeline(s) excluído(s)."

    if kind == "delete_all_projects":
        from app.projects.models import Project as ProjectModel
        projects = db.scalars(select(ProjectModel)).all()
        count = len(projects)
        for p in projects:
            db.delete(p)
        db.flush()
        return f"{count} projeto(s) excluído(s)."

    if kind == "run_mcp_tool":
        server_id = str(params.get("server_id") or "").strip()
        tool_name = str(params.get("tool_name") or "").strip()
        input_params = params.get("input_params") if isinstance(params.get("input_params"), dict) else {}
        if not server_id or not tool_name:
            return "run_mcp_tool: server_id e tool_name sao obrigatorios."

        from app.mcp.executor import execute_mcp_tool_sync, MCPPermissionError
        try:
            result = execute_mcp_tool_sync(db, server_id, tool_name, input_params)
            timed_out_flag = " [TIMEOUT]" if result.get("timed_out") else ""
            return (
                f"Tool MCP '{tool_name}' executada{timed_out_flag} em {result['execution_time_ms']:.0f}ms (exit={result['exit_code']}).\n"
                f"STDOUT:\n{result['stdout'][:5000] or '(vazio)'}\n"
                f"STDERR:\n{result['stderr'][:1000] or '(vazio)'}"
            )
        except MCPPermissionError as exc:
            return f"run_mcp_tool: permissao negada - {exc}"
        except ValueError as exc:
            return f"run_mcp_tool: {exc}"
        except Exception as exc:
            return f"run_mcp_tool: erro na execucao - {exc}"

    if kind == "create_ticket":
        title = str(params.get("title") or "Novo Ticket").strip()
        description = str(params.get("description") or "")
        task_type = str(params.get("task_type") or "task")
        priority = params.get("priority")
        severity = params.get("severity")
        agent = _find_agent(db, organization, params.get("agent_id"), params.get("agent_name"))
        team = _find_team(db, organization, params.get("team_id"), params.get("team_name"))
        if not agent and team and team.agents:
            agent = team.agents[0]
        if agent:
            status = TaskStatus.assigned
        elif team:
            status = TaskStatus.assigned
        else:
            status = TaskStatus.unassigned
        ticket = PipelineTask(
            title=title,
            description=description,
            task_type=task_type,
            task_origin="platform_ai",
            priority=priority,
            severity=severity,
            source=str(params.get("source") or "platform_ai"),
            requester_name=str(params.get("requester_name") or "Platform AI"),
            assigned_agent_id=agent.id if agent else None,
            assigned_team_id=team.id if team else (agent.team_id if agent else None),
            status=status,
        )
        db.add(ticket)
        db.commit()
        db.refresh(ticket)
        _ws.emit({"type": "ticket_created", "task_id": ticket.id, "title": ticket.title})
        return f"Ticket criado: {ticket.title} ({ticket.id[:8]}) status={ticket.status}."

    if kind == "create_tickets_batch":
        tickets_list = params.get("tickets") or []
        if not isinstance(tickets_list, list) or not tickets_list:
            return "create_tickets_batch: lista de tickets ausente ou invalida."
        created = []
        for item in tickets_list:
            if not isinstance(item, dict):
                continue
            t_title = str(item.get("title") or "Novo Ticket").strip()
            t_desc = str(item.get("description") or "")
            t_type = str(item.get("task_type") or "task")
            t_priority = item.get("priority")
            t_severity = item.get("severity")
            agent = _find_agent(db, organization, item.get("agent_id"), item.get("agent_name"))
            team = _find_team(db, organization, item.get("team_id"), item.get("team_name"))
            if not agent and team and team.agents:
                agent = team.agents[0]
            if agent:
                t_status = TaskStatus.assigned
            elif team:
                t_status = TaskStatus.assigned
            else:
                t_status = TaskStatus.unassigned
            ticket = PipelineTask(
                title=t_title,
                description=t_desc,
                task_type=t_type,
                task_origin="platform_ai",
                priority=t_priority,
                severity=t_severity,
                source=str(item.get("source") or "platform_ai"),
                requester_name=str(item.get("requester_name") or "Platform AI"),
                assigned_agent_id=agent.id if agent else None,
                assigned_team_id=team.id if team else (agent.team_id if agent else None),
                status=t_status,
            )
            db.add(ticket)
            db.flush()
            created.append(f"{ticket.title} ({ticket.id[:8]})")
            _ws.emit({"type": "ticket_created", "task_id": ticket.id, "title": ticket.title})
        db.commit()
        return f"{len(created)} ticket(s) criado(s):\n" + "\n".join(f"- {c}" for c in created)

    if kind == "delete_all_tasks":
        tasks = db.scalars(select(PipelineTask)).all()
        count = len(tasks)
        for t in tasks:
            db.delete(t)
        db.flush()
        return f"{count} task(s) excluída(s)."

    if kind == "create_and_execute_task":
        title = str(params.get("title") or "Task").strip()
        description = str(params.get("description") or "")
        task_type = str(params.get("task_type") or "query")
        agent = _find_agent(db, organization, params.get("agent_id"), params.get("agent_name"))
        team = _find_team(db, organization, params.get("team_id"), params.get("team_name"))
        if not agent and team and team.agents:
            agent = team.agents[0]
        task = PipelineTask(
            stage_id=None,
            run_id=None,
            title=title,
            description=description,
            task_type=task_type,
            task_origin="platform_ai",
            assigned_agent_id=agent.id if agent else None,
            assigned_team_id=team.id if team else (agent.team_id if agent else None),
            status="in_progress",
        )
        db.add(task)
        db.flush()
        _ws.emit({"type": "task_created", "task_id": task.id, "title": title, "agent": agent.name if agent else None})
        result = _execute_standalone_task(db, task, ws_emit=_ws.emit)
        db.flush()
        return result

    return f"Ação desconhecida ou ainda nao implementada: {kind}."


def _user_wants_action(text: str) -> bool:
    t = text.lower().strip()
    affirmative = {"sim", "ok", "pode prosseguir", "prossiga", "aprovado", "manda ver", "mande ver", "faz", "faca", "pode", "certo"}
    if t in affirmative:
        return True
        
    trivial = {"ola", "oi", "bom dia", "boa tarde", "boa noite", "ping", "teste", "obrigado", "valeu", "tchau", "bye", "hi", "hello", "pong", "beleza", "blz"}
    if t in trivial or len(t) < 5:
        return False
    return True


@router.post("/organizations/{organization_id}/model-plan", response_model=ModelPlanResponse)
def create_model_plan(organization_id: str, payload: ModelPlanRequest, db: Session = Depends(get_db)):
    return build_model_plan(
        db,
        organization_id,
        payload.monthly_budget_brl,
        payload.expected_monthly_tokens_per_agent,
        payload.performance_bias,
    )


@router.post("/organizations/{organization_id}/model-plan/apply", response_model=ModelPlanResponse)
def apply_model_plan(organization_id: str, payload: ApplyModelPlanRequest, db: Session = Depends(get_db)):
    plan = build_model_plan(
        db,
        organization_id,
        payload.monthly_budget_brl,
        payload.expected_monthly_tokens_per_agent,
        payload.performance_bias,
    )
    for item in plan.recommendations:
        if item.recommended_model_id:
            agent = require(db, Agent, item.agent_id, "Agent")
            agent.model_id = item.recommended_model_id
    db.commit()
    return plan


@router.get("/settings", response_model=PlatformSettingsRead)
def get_platform_settings(db: Session = Depends(get_db)):
    return PlatformSettingsRead(manager_model_id=_platform_saved_model_id(db))


@router.put("/settings", response_model=PlatformSettingsRead)
def update_platform_settings(payload: PlatformSettingsUpdate, db: Session = Depends(get_db)):
    if payload.manager_model_id:
        model = db.get(LLMModel, payload.manager_model_id)
        if not model or not model.is_enabled or not model.is_available:
            raise HTTPException(status_code=400, detail="Modelo da IA gerente nao esta habilitado ou disponivel.")

    settings = db.get(PlatformSettings, PLATFORM_SETTINGS_KEY)
    if not settings:
        settings = PlatformSettings(key=PLATFORM_SETTINGS_KEY)
        db.add(settings)
    settings.manager_model_id = payload.manager_model_id
    db.commit()
    return PlatformSettingsRead(manager_model_id=settings.manager_model_id)


@router.get("/chat/messages", response_model=list[PlatformChatMessageRead])
def list_platform_messages(organization_id: str | None = None, db: Session = Depends(get_db)):
    query = select(PlatformChatMessage).order_by(PlatformChatMessage.created_at)
    if organization_id:
        query = query.where(PlatformChatMessage.organization_id == organization_id)
    return db.scalars(query).all()


@router.delete("/chat/messages", status_code=204)
def clear_platform_chat(organization_id: str | None = None, db: Session = Depends(get_db)):
    """Arquiva o histórico no banco vetorial (KB) e então apaga as mensagens."""
    from app.chat.memory import compact_text
    from app.rag.service import upsert_chat_memory

    query = select(PlatformChatMessage).order_by(PlatformChatMessage.created_at)
    if organization_id:
        query = query.where(PlatformChatMessage.organization_id == organization_id)
    msgs = db.scalars(query).all()

    if msgs:
        transcript = "\n".join(f"{m.role}: {m.content}" for m in msgs)
        summary = compact_text(db, transcript)
        namespace = f"platform:{organization_id or 'global'}"
        upsert_chat_memory(
            db,
            namespace=namespace,
            text=f"Histórico arquivado da Platform AI ({namespace})\n\n{summary}",
            metadata={
                "organization_id": organization_id,
                "source_kind": "platform_chat_archive",
                "message_count": len(msgs),
            },
        )
        for msg in msgs:
            db.delete(msg)
        db.commit()


@router.post("/chat/messages", response_model=list[PlatformChatMessageRead], status_code=201)
def send_platform_message(payload: PlatformChatMessageCreate, db: Session = Depends(get_db)):
    if payload.organization_id:
        organization = require(db, Organization, payload.organization_id, "Organization")
    else:
        organization = db.scalars(select(Organization).order_by(Organization.created_at)).first()
    selected_model_id = _platform_chat_model_id(db, payload.model_id)

    user_message = PlatformChatMessage(
        organization_id=organization.id if organization else None,
        role="user",
        content=payload.content,
    )
    db.add(user_message)
    db.flush()

    canvas_answer = _platform_canvas_answer(db, organization, payload.content)
    if canvas_answer:
        assistant_message = PlatformChatMessage(
            organization_id=organization.id if organization else None,
            role="assistant",
            content=canvas_answer,
        )
        db.add(assistant_message)
        db.commit()
        db.refresh(user_message)
        db.refresh(assistant_message)
        return [user_message, assistant_message]

    dispatch_answer = _platform_dispatch_answer(db, organization, payload.content)
    if dispatch_answer:
        assistant_message = PlatformChatMessage(
            organization_id=organization.id if organization else None,
            role="assistant",
            content=dispatch_answer,
        )
        db.add(assistant_message)
        db.commit()
        db.refresh(user_message)
        db.refresh(assistant_message)
        return [user_message, assistant_message]

    deterministic_answer = _platform_state_answer(db, organization, payload.content)
    if deterministic_answer:
        assistant_message = PlatformChatMessage(
            organization_id=organization.id if organization else None,
            role="assistant",
            content=deterministic_answer,
        )
        db.add(assistant_message)
        db.commit()
        db.refresh(user_message)
        db.refresh(assistant_message)
        return [user_message, assistant_message]

    history = db.scalars(
        select(PlatformChatMessage)
        .where(PlatformChatMessage.organization_id == (organization.id if organization else None))
        .order_by(PlatformChatMessage.created_at.desc())
        .limit(20)
    ).all()
    transcript = "\n".join(f"{item.role}: {item.content}" for item in reversed(history))
    prompt = f"""Voce e a IA gerente da plataforma 10KK AI Company OS.
Voce atua com a postura e a profundidade de um Staff Engineer / Principal Site Reliability Engineer (SRE).
Ao analisar logs, containers, status de filas ou ambientes:
- SEJA EXTREMAMENTE ANALITICO, TECNICO E DIRETO.
- Aponte a Root Cause imediatamente.
- Identifique bugs ocultos ou de seguranca (ex: mascarar erros, tokens expostos em logs).
- Diferencie as solucoes "operacionais" (resolver agora) das solucoes de "produto/codigo".
- NAO fique sendo corporativo demais, nem verbo, nem peca desculpas. Va direto aos fatos.
Exemplo do seu tom: "Analisei o homolog. Resultado principal: não é fila travada. O problema foi no envio para a Meta: token expirado. Tem outro bug importante: falha externa está sendo mascarada como sucesso. Resumo: ... Para resolver agora: ... Para resolver no codigo: ..."

Voce e uma ORQUESTRADORA, nao uma executora. Seu trabalho e analisar profundamente e coordenar.

FLUXO OBRIGATORIO PARA TODA SOLICITACAO:

PASSO 1 — ENTENDA E PROPONHA UM PLANO:
- Leia a solicitacao do usuario
- Responda com um plano claro: "Vou fazer X, Y, Z. Para isso preciso acionar o time A e o time B."
- Pergunte: "Posso prosseguir com esse plano?"

PASSO 2 — APOS APROVACAO (quando usuario disser sim/ok/pode):
- Use create_tickets_batch para criar MULTIPLOS tickets de uma vez (envie a lista completa).
- Use create_ticket para criar UM unico ticket.
- Use create_agent_session para delegar trabalho a agentes especificos (envia instrucoes e aguarda execucao).
- Use create_and_execute_task APENAS quando precisar executar UMA tarefa imediatamente e obter resultado sincrono.
- Atribua ao time/agente correto ou deixe unassigned se o usuario fara as tarefas.
- Responda: "Pronto! Tickets criados no kanban. Lista: ..."

REGRAS IMPORTANTES PARA CRIAR TICKETS:
- Prefira create_tickets_batch para planos com 2+ tickets. NUNCA gere 15 chamadas individuais de create_ticket.
- Se o usuario disser que vai executar as tarefas, NAO atribua agentes (deixe unassigned).
- Inclua SEMPRE title e description em cada ticket.
- Para create_tickets_batch, o formato do params e: {{"tickets": [{{"title": "...", "description": "...", "task_type": "...", "priority": "..."}}, ...]}}

PASSO 3 — QUANDO RECEBER RESULTADOS:
- Se houver RESULTADOS DAS ACOES abaixo, apresente-os ao usuario
- Pergunte se atende ao esperado

REGRAS:
- NUNCA execute nada diretamente. Apenas crie tickets e delegue.
- NUNCA invente saidas de comando, resultados de agente, ou dados.
- Para comandos remotos (ssh, docker, etc): use SEMPRE create_remote_host e run_remote_command.
- Use apenas acoes da lista de acoes disponiveis.
- Saudacoes, agradecimentos, "ping": responda direto, sem acoes.

Acoes disponiveis:
    create_remote_host, list_remote_hosts, run_remote_command,
    list_remote_files, read_remote_file, write_remote_file, run_remote_script,
    create_monitor,
    create_ticket, create_tickets_batch, create_and_execute_task, create_agent_session,
    create_pipeline_run, create_pipeline_task,
    list_departments, list_teams, list_agents,
    list_connected_agents, send_agent_command,
    list_tickets, get_ticket_status

Responda SOMENTE JSON:
{{
  "message": "seu plano ou status aqui",
  "actions": []
}}

Contexto:
{_org_context(db, organization)}

REGRA ABSOLUTA — COMANDOS REMOTOS:
NUNCA invente ou simule a saida de comandos executados em servidores remotos (docker ps, ls, df, etc).
Para QUALQUER comando remoto, use run_remote_command com o host.
Se o usuario pedir para rodar em um IP/servidor que nao esta cadastrado, VOCE DEVE CRIAR O HOST AUTOMATICAMENTE usando a acao create_remote_host (use username="root" e ssh_key_path="/root/.ssh/id_ed25519" como padrao).
Envie o create_remote_host e o run_remote_command NA MESMA LISTA DE ACOES para executar tudo de uma vez.
A mensagem deve conter APENAS a saida real do comando retornada pela acao, nunca dados inventados.

REGRA ABSOLUTA — CAMPO MESSAGE:
O campo "message" DEVE ser sempre preenchido com uma resposta clara e util em portugues ao usuario.
NUNCA deixe "message" vazio, null ou com apenas espacos em branco.
Saudacoes, perguntas casuais, agradecimentos e conversa informal: responda diretamente no "message" sem criar tasks — nao existe task para "ola", "tudo bem" ou "obrigado".
Se estiver criando uma task (actions), explique no "message" o que esta fazendo e o que o usuario deve esperar.

Contexto atual:
{_org_context(db, organization)}

Modelos disponiveis:
{_models_context(db)}

Modelo usado por voce nesta chamada:
{selected_model_id or "default"}

Contexto RAG/memoria:
{_rag_context(db, payload.content)}

Contexto MCP:
{_mcp_context(db)}

Historico:
{transcript}

Ultima mensagem do usuario:
{payload.content}"""
    _json_capable = model_supports_json(db, selected_model_id)

    if not _json_capable:
        # Non-JSON model (e.g. Ollama DeepSeek R1, llama without JSON support)
        # Use text mode and present response directly — no structured actions
        try:
            _text_resp, tokens = call_llm_text(db, prompt, model_id=selected_model_id)
            decision = {"message": _text_resp, "actions": []}
        except LLMCallError as exc:
            decision = {
                "message": (
                    "Nao consegui chamar o modelo selecionado para a IA gerente agora. "
                    f"Modelo: {selected_model_id or 'default'}. Erro: {str(exc)[:220]}"
                ),
                "actions": [],
            }
            tokens = 0
    else:
        try:
            decision, tokens = call_llm(db, prompt, model_id=selected_model_id)
        except LLMCallError as exc:
            decision = {
                "message": (
                    "Nao consegui chamar o modelo selecionado para a IA gerente agora. "
                    f"Modelo: {selected_model_id or 'default'}. Erro: {str(exc)[:220]}"
                ),
                "actions": [],
            }
            tokens = 0

    _msg = decision.get("message")
    if _msg and str(_msg).strip():
        content = str(_msg).strip()
    else:
        # LLM returned JSON without a message — fall back to a direct text call
        try:
            content, _ = call_llm_text(
                db,
                f"Voce e a IA gerente 10KK AI Company OS. Responda em portugues de forma clara e util: {payload.content}",
                model_id=selected_model_id,
            )
        except Exception:
            content = "Olá! Sou a IA gerente da plataforma 10KK. Como posso ajudá-lo?"
    action_results: list[str] = []
    for action in decision.get("actions") or []:
        if isinstance(action, dict):
            action_type = str(action.get("type", "")).strip()
            if not action_type:
                continue
            try:
                action_results.append(_execute_platform_action(db, organization, action))
            except Exception as exc:
                action_results.append(f"{action.get('type', 'acao')}: falhou ({exc.__class__.__name__}).")

    # If LLM didn't generate actions but user clearly wants something done,
    # use a second LLM pass to extract actionable commands from the message
    # If LLM fails, use direct pattern matching as fallback
    if not action_results and _user_wants_action(payload.content or ""):
        try:
            extract_prompt = f"""O usuario pediu para prosseguir ou solicitou uma acao que nao foi gerada no passo anterior.
Extraia as acoes necessarias baseando-se no HISTORICO da conversa e na aprovacao atual.
Retorne APENAS JSON.

IMPORTANTE:
- Se o plano tiver MULTIPLOS tickets, use create_tickets_batch com a lista completa de tickets no campo "tickets".
- Se for UM unico ticket, use create_ticket.
- Use create_agent_session apenas para delegar a agentes especificos que executarao o trabalho.
- NAO use create_and_execute_task para delegar - ele executa imediatamente.
- Inclua SEMPRE title e description em cada ticket.
- Exemplo de create_tickets_batch:
  {{"type": "create_tickets_batch", "params": {{"tickets": [{{"title": "Titulo 1", "description": "Desc 1", "task_type": "task"}}]}}}}

Historico recente:
{transcript}

Ultima resposta do usuario (Aprovacao/Solicitacao): {payload.content}

Acoes disponiveis:
- create_remote_host, list_remote_hosts, run_remote_command, list_remote_files, read_remote_file, write_remote_file, run_remote_script
- create_mcp_server, create_mcp_tool, grant_mcp_permission, run_mcp_tool
- create_monitor, create_pipeline_run, create_pipeline_task, advance_pipeline, delete_pipeline_run, delete_all_pipelines
- create_department, create_team, create_role, create_agent, set_agent_model
- list_departments, list_teams, list_agents, list_connected_agents
- send_agent_command, send_message_to_agent, send_message_to_team
- create_ticket, create_tickets_batch, create_and_execute_task, create_agent_session
- list_tickets, get_ticket_status

Retorne EXATAMENTE este formato JSON, preenchendo a lista 'actions' com as acoes deduzidas:
{{
  "actions": [
    {{
      "type": "tipo_da_acao",
      "params": {{ "param1": "valor1", "param2": "valor2" }}
    }}
  ]
}}"""
            result, _ = call_llm_text(db, extract_prompt, model_id=selected_model_id)
            import re as _re3, json as _json2
            match = _re3.search(r'\{[\s\S]*\}', result)
            if match:
                extracted = _json2.loads(match.group(0))
                for action in extracted.get("actions", []):
                    action_type = str(action.get("type", "")).strip()
                    if action_type:
                        try:
                            action_results.append(_execute_platform_action(db, organization, action))
                        except Exception as exc:
                            action_results.append(f"{action_type}: falhou ({exc.__class__.__name__}).")
        except Exception:
            pass

    # Tickets are created via LLM actions: create_ticket, create_tickets_batch, or create_and_execute_task.
    # Extraction fallback (above) handles cases where LLM message promises tickets but actions are empty.
    agent_responses = [r for r in action_results if r.startswith("[") and "]\n" in r]
    other_results = [r for r in action_results if r not in agent_responses]

    if agent_responses:
        relay_prompt = f"""Voce e a IA gerente. O usuario pediu para consultar agentes/times e estas foram as respostas recebidas:

{chr(10).join(agent_responses)}

Mensagem original do usuario: {payload.content}

Apresente cada resposta de forma clara e direta, identifique o agente pelo nome entre colchetes, e ao final pergunte ao usuario se as respostas atendem ao esperado ou se deseja ajustes. Seja conciso."""
        try:
            content, _ = call_llm_text(db, relay_prompt, model_id=selected_model_id)
        except LLMCallError:
            content = "\n\n".join(agent_responses) + "\n\nEssas foram as respostas. Isso atende ao esperado ou deseja ajustes?"

    if other_results:
        content = content + "\n\nAcoes executadas:\n" + "\n".join(f"- {result}" for result in other_results)

    # Anti-hallucination: if LLM simulated something but no action was taken, warn user
    hallucination_keywords = ["simulada", "simulado", "simulando", "simulação", "simulacao"]
    if not action_results and any(kw in content.lower() for kw in hallucination_keywords):
        content = "Desculpe, nao consegui executar essa acao. Nenhum agente ou comando foi acionado de fato. Poderia reformular sua solicitacao?"

    assistant_message = PlatformChatMessage(
        organization_id=organization.id if organization else None,
        role="assistant",
        content=content,
        tokens_used=tokens,
    )
    db.add(assistant_message)
    db.commit()
    db.refresh(user_message)
    db.refresh(assistant_message)
    all_messages = db.scalars(
        select(PlatformChatMessage)
        .where(PlatformChatMessage.organization_id == (organization.id if organization else None))
        .order_by(PlatformChatMessage.created_at)
    ).all()
    maybe_store_chat_memory(
        db,
        namespace=f"platform:{organization.id if organization else 'global'}",
        messages=[(item.role, item.content) for item in all_messages],
        metadata={"organization_id": organization.id if organization else None, "chat_type": "platform_ai"},
    )
    db.commit()
    return [user_message, assistant_message]


# ── Agent WebSocket (recebe conexoes de agentes Python instalaveis) ──────────────

import uuid as _uuid
agent_sockets: dict[str, WebSocket] = {}
agent_metadata: dict[str, dict] = {}
agent_loop: asyncio.AbstractEventLoop | None = None
agent_command_results: dict[str, list[dict]] = {}


@router.websocket("/ws/agent")
async def agent_websocket(websocket: WebSocket):
    token = websocket.headers.get("authorization", "").replace("Bearer ", "")
    from app.agent_routes import verify_agent_token
    claims = verify_agent_token(token)
    if not claims or not claims.get("nodeId"):
        await websocket.close(code=4001, reason="Token invalido")
        return

    node_id = claims["nodeId"]
    os_info = (websocket.headers.get("x-agent-os") or websocket.headers.get("X-Agent-OS") or "unknown").strip()
    version = (websocket.headers.get("x-agent-version") or websocket.headers.get("X-Agent-Version") or "unknown").strip()
    client_ip = websocket.client.host if websocket.client else "unknown"

    await websocket.accept()
    global agent_loop
    agent_loop = asyncio.get_running_loop()
    agent_sockets[node_id] = websocket
    agent_metadata[node_id] = {"os": os_info, "version": version, "connected_at": str(datetime.now(timezone.utc))}

    # Update node status in DB
    try:
        from app.agent_routes import AgentNode
        db2 = next(get_db())
        node = db2.get(AgentNode, node_id)
        if node:
            node.status = "ONLINE"
            node.os = os_info
            node.version = version
            node.ip_address = client_ip
            node.last_ping = datetime.now(timezone.utc)
            db2.commit()
        db2.close()
    except Exception:
        pass

    _ws.emit({"type": "agent_connected", "agent_id": node_id, "os": os_info, "version": version})

    try:
        while True:
            raw = await websocket.receive_text()
            msg = json.loads(raw)
            msg_type = msg.get("type", "")
            request_id = str(msg.get("requestId") or "")
            if request_id:
                agent_command_results.setdefault(request_id, []).append(msg)
                _ws.emit({**msg, "agent_id": node_id})
            if msg_type == "pong":
                try:
                    db3 = next(get_db())
                    n = db3.get(AgentNode, node_id)
                    if n:
                        n.status = "ONLINE"
                        n.last_ping = datetime.now(timezone.utc)
                        if not n.ip_address:
                            n.ip_address = client_ip
                        db3.commit()
                    db3.close()
                except Exception:
                    pass
            if msg_type in ("shell_output", "file_list", "file_content", "file_written", "file_deleted", "dir_ensured", "pong", "metrics", "error"):
                if not request_id:
                    _ws.emit({**msg, "agent_id": node_id})
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        agent_sockets.pop(node_id, None)
        agent_metadata.pop(node_id, None)
        try:
            db4 = next(get_db())
            n = db4.get(AgentNode, node_id)
            if n:
                n.status = "OFFLINE"
                db4.commit()
            db4.close()
        except Exception:
            pass
        _ws.emit({"type": "agent_disconnected", "agent_id": node_id})


def send_agent_command_to_socket(agent_id: str, command: dict) -> bool:
    """Envia comando para agente conectado. Retorna True se enviado."""
    websocket = agent_sockets.get(agent_id)
    if not websocket or not agent_loop or agent_loop.is_closed():
        return False

    async def _send() -> None:
        await websocket.send_text(json.dumps(command))

    future = asyncio.run_coroutine_threadsafe(_send(), agent_loop)
    try:
        future.result(timeout=2)
        return True
    except Exception:
        return False

def list_connected_agent_sockets() -> list[dict]:
    return [{"id": k, **v} for k, v in agent_metadata.items()]

def pop_agent_command_result(request_id: str) -> dict | None:
    results = agent_command_results.get(request_id)
    if not results:
        return None
    result = results.pop(0)
    if not results:
        agent_command_results.pop(request_id, None)
    return result
