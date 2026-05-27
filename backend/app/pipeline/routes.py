import json
import re
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from sqlalchemy import text, update as sa_update

from app.database import get_db
from app.llm.caller import LLMCallError, call_llm_text
from app.organization.models import Agent, Team


def _safe_emit(event: dict) -> None:
    try:
        from app.platform.routes import _ws
        _ws.emit(event)
    except Exception:
        pass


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
- NÃO existe: e-commerce, formulário de contato, página de produtos, newsletter, "Sobre Nós", carrinho de compras.
- Ao executar tasks de QA/teste, analise os módulos REAIS desta plataforma listados acima."""


def _execute_task_with_agent(db: Session, task: "PipelineTask") -> str:
    """Calls the assigned agent LLM and saves the result to task.output."""
    from app.pipeline.models import TaskStatus as _TaskStatus  # inline to avoid circular at definition time
    agent = db.get(Agent, task.assigned_agent_id) if task.assigned_agent_id else None
    role_name = agent.role.name if agent and agent.role else "Agente"
    agent_name = agent.name if agent else "Agente Genérico"
    model_id = agent.model_id if agent else None

    from app.qa_browser.api_runner import is_qa_task as _is_qa_check
    _is_qa = _is_qa_check(task.task_type, task.title, task.description or "")

    # Unified agent context (platform + KB + MCP + RAG)
    from app.pipeline.agent_context import build_agent_context
    agent_context = build_agent_context(db, task, agent)

    # Real API + browser evidence for QA tasks
    qa_evidence = ""
    if _is_qa:
        try:
            from app.qa_browser.api_runner import format_evidence, run_platform_api_tests
            qa_evidence += "\n\n---\n## EVIDÊNCIA REAL DE TESTES DE API\n\n" + format_evidence(run_platform_api_tests())
        except Exception:
            pass
        try:
            from app.qa_browser.browser_runner import format_browser_evidence, run_frontend_tests
            qa_evidence += "\n\n---\n## EVIDÊNCIA REAL DE TESTES DE BROWSER (Playwright)\n\n" + format_browser_evidence(run_frontend_tests())
        except Exception:
            pass

    # Load (or generate) the Roteiro QA from Projects KB
    roteiro_section = ""
    if _is_qa:
        try:
            from app.qa_browser.qa_workflow import fetch_roteiro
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
            "Inclua análises, conclusões e qualquer output concreto exigido pela task.\n"
            "Referencie sempre os módulos e funcionalidades REAIS da plataforma."
        )

    prompt = f"""Você é {agent_name}, com o papel de {role_name}.

{agent_context}

Execute a seguinte task com detalhes e profissionalismo. Sua resposta será a evidência oficial do trabalho.

TÍTULO: {task.title}
TIPO: {task.task_type}
DESCRIÇÃO:
{task.description or 'Sem descrição adicional.'}{qa_evidence}{roteiro_section}

{_closing}"""

    try:
        result, _ = call_llm_text(db, prompt, model_id=model_id)
    except LLMCallError as exc:
        result = f"Erro ao executar task: {exc}"
        task.status = _TaskStatus.failed
        task.error = result
    else:
        task.status = _TaskStatus.done
        task.completed_at = datetime.now(timezone.utc)

    task.output = result

    # QA post-processing: Human Approval (pass) or ITIL Incidents (fail)
    if _is_qa:
        try:
            from app.qa_browser.qa_workflow import finalize_qa
            finalize_qa(db, task, agent_name, result)
        except Exception as exc:
            logger.warning("QA finalize error: %s", exc)

    return result


def _clear_agent_session_stage_refs(db: Session, stage_ids: list[str]) -> None:
    if stage_ids:
        db.execute(
            text("UPDATE agent_sessions SET pipeline_stage_id = NULL WHERE pipeline_stage_id = ANY(:ids)"),
            {"ids": stage_ids},
        )
from app.pipeline.models import (
    PipelineRun,
    PipelineStage,
    PipelineStageType,
    PipelineStatus,
    PipelineTask,
    SOFTWARE_PIPELINE_STAGES,
    STAGE_LABELS,
    TaskStatus,
)
from app.pipeline.schemas import (
    AdvancePipelineRequest,
    ClaimTaskRequest,
    CompleteTaskRequest,
    PipelineRunCreate,
    PipelineRunRead,
    PipelineStageRead,
    PipelineTaskCreate,
    PipelineTaskRead,
    StandaloneTaskCreate,
    TaskBoardItemRead,
    TaskStatusUpdateRequest,
)

router = APIRouter(prefix="/api/pipelines", tags=["pipelines"])

_STAGE_ORDER = [s.value for s in SOFTWARE_PIPELINE_STAGES] + ["itil_fix"]

_STAGE_TEAM_TYPE = {
    "architecture": "architecture",
    "arch_review": "architecture",
    "sprint_planning": "product",
    "development": "development",
    "code_review": "development",
    "qa": "qa",
    "devops": "operations",
    "itil_fix": "operations",
}


def _pick_agents_for_stage(db: Session, stage_type: str, run: PipelineRun) -> list[Agent]:
    team_type = _STAGE_TEAM_TYPE.get(stage_type)
    if not team_type or not run.organization_id:
        return []
    teams = db.scalars(
        select(Team).where(Team.team_type == team_type)
    ).all()
    agents: list[Agent] = []
    for team in teams:
        agents.extend(team.agents)
    return agents


def _require(db, model, entity_id, name):
    obj = db.get(model, entity_id)
    if not obj:
        raise HTTPException(status_code=404, detail=f"{name} not found")
    return obj


def _create_software_stages(db: Session, run_id: str):
    for i, stage_type in enumerate(SOFTWARE_PIPELINE_STAGES):
        stage = PipelineStage(run_id=run_id, stage_type=stage_type.value, stage_order=str(i).zfill(3))
        db.add(stage)
    db.flush()


def _ordered_stages(db: Session, run_id: str):
    stages = db.scalars(
        select(PipelineStage).where(PipelineStage.run_id == run_id)
    ).all()
    return sorted(
        stages,
        key=lambda s: (
            int(s.stage_order) if s.stage_order and s.stage_order.isdigit()
            else (_STAGE_ORDER.index(s.stage_type) if s.stage_type in _STAGE_ORDER else 99)
        ),
    )


@router.get("", response_model=list[PipelineRunRead])
def list_runs(organization_id: str | None = None, db: Session = Depends(get_db)):
    query = select(PipelineRun).order_by(PipelineRun.created_at.desc())
    if organization_id:
        query = query.where(PipelineRun.organization_id == organization_id)
    return db.scalars(query).all()


@router.post("", response_model=PipelineRunRead, status_code=201)
def create_run(payload: PipelineRunCreate, db: Session = Depends(get_db)):
    run = PipelineRun(
        title=payload.title,
        description=payload.description,
        pipeline_type=payload.pipeline_type,
        organization_id=payload.organization_id,
    )
    db.add(run)
    db.flush()
    if payload.pipeline_type == "software":
        _create_software_stages(db, run.id)
    db.commit()
    db.refresh(run)
    return run


@router.delete("", status_code=204)
def delete_all_runs(db: Session = Depends(get_db)):
    stage_ids = db.scalars(select(PipelineStage.id)).all()
    _clear_agent_session_stage_refs(db, list(stage_ids))
    for run in db.scalars(select(PipelineRun)).all():
        db.delete(run)
    db.commit()


@router.get("/tasks", response_model=list[TaskBoardItemRead])
def list_all_tasks(
    origin: str | None = None,
    status: str | None = None,
    db: Session = Depends(get_db),
):
    query = select(PipelineTask)
    if origin:
        query = query.where(PipelineTask.task_origin == origin)
    if status:
        query = query.where(PipelineTask.status == status)
    tasks = db.scalars(query.order_by(PipelineTask.created_at.desc())).all()
    result = []
    for task in tasks:
        run = db.get(PipelineRun, task.run_id) if task.run_id else None
        stage = db.get(PipelineStage, task.stage_id) if task.stage_id else None
        origin_val = getattr(task, "task_origin", "manual") or "manual"
        result.append(
            TaskBoardItemRead(
                id=task.id,
                stage_id=task.stage_id,
                run_id=task.run_id,
                run_title=run.title if run else "Ad-hoc",
                stage_type=stage.stage_type if stage else origin_val,
                stage_label=STAGE_LABELS.get(stage.stage_type, stage.stage_type) if stage else origin_val.capitalize(),
                title=task.title,
                description=task.description,
                task_type=task.task_type,
                task_origin=origin_val,
                assigned_team_id=task.assigned_team_id,
                assigned_agent_id=task.assigned_agent_id,
                human_assignee=task.human_assignee,
                status=task.status,
                output=task.output,
                error=task.error,
                completed_at=task.completed_at,
                created_at=task.created_at,
                updated_at=task.updated_at,
            )
        )
    return result


@router.post("/tasks", response_model=PipelineTaskRead, status_code=201)
def create_standalone_task(payload: StandaloneTaskCreate, db: Session = Depends(get_db)):
    task = PipelineTask(
        stage_id=None,
        run_id=None,
        title=payload.title,
        description=payload.description,
        task_type=payload.task_type,
        task_origin=payload.task_origin,
        assigned_team_id=payload.assigned_team_id,
        assigned_agent_id=payload.assigned_agent_id,
        status=TaskStatus.unassigned,
    )
    db.add(task)
    db.flush()
    if payload.auto_execute and task.assigned_agent_id:
        task.status = TaskStatus.in_progress
        _execute_task_with_agent(db, task)
    db.commit()
    db.refresh(task)
    return task


@router.get("/{run_id}", response_model=PipelineRunRead)
def get_run(run_id: str, db: Session = Depends(get_db)):
    return _require(db, PipelineRun, run_id, "PipelineRun")


@router.delete("/{run_id}", status_code=204)
def delete_run(run_id: str, db: Session = Depends(get_db)):
    run = _require(db, PipelineRun, run_id, "PipelineRun")
    stage_ids = [s.id for s in db.scalars(select(PipelineStage).where(PipelineStage.run_id == run_id)).all()]
    _clear_agent_session_stage_refs(db, stage_ids)
    db.delete(run)
    db.commit()


@router.post("/{run_id}/start", response_model=PipelineRunRead)
def start_run(run_id: str, db: Session = Depends(get_db)):
    run = _require(db, PipelineRun, run_id, "PipelineRun")
    if run.status != PipelineStatus.pending:
        raise HTTPException(status_code=400, detail="Pipeline already started")
    stages = _ordered_stages(db, run_id)
    first_stage = stages[0] if stages else None
    if first_stage:
        first_stage.status = PipelineStatus.running
        run.current_stage = first_stage.stage_type
    run.status = PipelineStatus.running
    db.commit()
    db.refresh(run)
    return run


@router.post("/{run_id}/advance", response_model=PipelineRunRead)
def advance_run(run_id: str, payload: AdvancePipelineRequest, db: Session = Depends(get_db)):
    run = _require(db, PipelineRun, run_id, "PipelineRun")
    if run.status not in (PipelineStatus.running, PipelineStatus.waiting_human):
        raise HTTPException(status_code=400, detail="Pipeline is not in an advanceable state")

    stages = _ordered_stages(db, run_id)
    current_stage = next((s for s in stages if s.status == PipelineStatus.running), None)

    if current_stage:
        if not payload.approved:
            run.status = PipelineStatus.failed
            current_stage.status = PipelineStatus.failed
            db.commit()
            db.refresh(run)
            return run
        current_stage.status = PipelineStatus.completed
        current_stage.result_summary = payload.result_summary
        current_stage.completed_at = datetime.now(timezone.utc)
        label = STAGE_LABELS.get(current_stage.stage_type, current_stage.stage_type)
        if run.accumulated_context:
            run.accumulated_context += f"\n\n[{label}]\n{payload.result_summary or ''}"
        else:
            run.accumulated_context = f"[{label}]\n{payload.result_summary or ''}"

    pending = [s for s in stages if s.status == PipelineStatus.pending]
    if pending:
        next_stage = pending[0]
        next_stage.status = PipelineStatus.running
        run.current_stage = next_stage.stage_type
        run.status = PipelineStatus.running
    else:
        run.status = PipelineStatus.completed
        run.current_stage = None

    db.commit()
    db.refresh(run)
    return run


@router.get("/{run_id}/stages", response_model=list[PipelineStageRead])
def list_stages(run_id: str, db: Session = Depends(get_db)):
    _require(db, PipelineRun, run_id, "PipelineRun")
    return _ordered_stages(db, run_id)


@router.post("/{run_id}/stages/{stage_id}/tasks", response_model=PipelineTaskRead, status_code=201)
def create_task(run_id: str, stage_id: str, payload: PipelineTaskCreate, db: Session = Depends(get_db)):
    _require(db, PipelineRun, run_id, "PipelineRun")
    _require(db, PipelineStage, stage_id, "PipelineStage")
    task = PipelineTask(
        stage_id=stage_id,
        run_id=run_id,
        title=payload.title,
        description=payload.description,
        task_type=payload.task_type,
        assigned_team_id=payload.assigned_team_id,
        assigned_agent_id=payload.assigned_agent_id,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@router.post("/{run_id}/generate-tasks", response_model=list)
def generate_tasks(run_id: str, db: Session = Depends(get_db)):
    run = _require(db, PipelineRun, run_id, "PipelineRun")
    stages = _ordered_stages(db, run_id)
    active_stage = next((s for s in stages if s.status == PipelineStatus.running), None)
    if not active_stage:
        raise HTTPException(status_code=400, detail="No active stage to generate tasks for")

    context = run.accumulated_context or run.description or run.title
    stage_label = STAGE_LABELS.get(active_stage.stage_type, active_stage.stage_type)
    prompt = f"""Você é um Product Owner experiente. Com base no contexto do projeto abaixo, gere as tasks para a etapa '{stage_label}'.

CONTEXTO DO PROJETO:
{context[:3000]}

Retorne um JSON com a lista de tasks no formato:
{{
  "tasks": [
    {{"title": "...", "description": "...", "task_type": "feature|test|review|deploy|fix"}},
    ...
  ]
}}

Gere entre 3 e 7 tasks relevantes e específicas para a etapa '{stage_label}'.
Para sprint_planning: gere user stories e tarefas técnicas do backlog.
Para development: gere tarefas de implementação por componente.
Para code_review: gere checklists de revisão.
Para qa: gere casos de teste.
Para devops: gere tarefas de deploy e infra."""

    try:
        raw, _ = call_llm_text(db, prompt)
        match = re.search(r'\{[\s\S]*\}', raw)
        parsed = json.loads(match.group(0)) if match else {"tasks": []}
        task_defs = parsed.get("tasks", [])
    except (LLMCallError, Exception):
        task_defs = [
            {"title": f"Implementar {run.title}", "description": "Tarefa gerada automaticamente.", "task_type": "feature"},
            {"title": f"Revisar entregáveis da etapa {stage_label}", "description": "", "task_type": "review"},
            {"title": f"Validar resultado da etapa {stage_label}", "description": "", "task_type": "test"},
        ]

    agents = _pick_agents_for_stage(db, active_stage.stage_type, run)
    created = []
    for i, t in enumerate(task_defs[:8]):
        agent = agents[i % len(agents)] if agents else None
        task = PipelineTask(
            stage_id=active_stage.id,
            run_id=run.id,
            title=str(t.get("title", "Task")),
            description=str(t.get("description", "")),
            task_type=str(t.get("task_type", "feature")),
            assigned_agent_id=agent.id if agent else None,
            assigned_team_id=agent.team_id if agent else None,
            status=TaskStatus.claimed if agent else TaskStatus.pending,
        )
        db.add(task)
        db.flush()
        created.append({"id": task.id, "title": task.title, "task_type": task.task_type, "assigned_agent_id": task.assigned_agent_id})

    db.commit()
    return created


# ── Task endpoints ─────────────────────────────────────────────────────────────
# NOTE: specific paths (/tasks/pending, /tasks/board) MUST be declared before
# the parameterized path /tasks/{task_id} so FastAPI routes them correctly.

@router.get("/tasks/pending", response_model=list[PipelineTaskRead])
def list_pending_tasks(
    team_id: str | None = None,
    agent_id: str | None = None,
    db: Session = Depends(get_db),
):
    query = select(PipelineTask).where(
        PipelineTask.status.in_([TaskStatus.unassigned, TaskStatus.pending])
    )
    if team_id:
        query = query.where(PipelineTask.assigned_team_id == team_id)
    if agent_id:
        query = query.where(PipelineTask.assigned_agent_id == agent_id)
    return db.scalars(query.order_by(PipelineTask.created_at)).all()


@router.get("/tasks/board", response_model=list[TaskBoardItemRead])
def board_tasks(
    run_id: str | None = None,
    team_id: str | None = None,
    human_assignee: str | None = None,
    db: Session = Depends(get_db),
):
    query = select(PipelineTask)
    if run_id:
        query = query.where(PipelineTask.run_id == run_id)
    if team_id:
        query = query.where(PipelineTask.assigned_team_id == team_id)
    if human_assignee:
        query = query.where(PipelineTask.human_assignee == human_assignee)
    tasks = db.scalars(query.order_by(PipelineTask.created_at.desc())).all()

    result = []
    for task in tasks:
        run = db.get(PipelineRun, task.run_id) if task.run_id else None
        stage = db.get(PipelineStage, task.stage_id) if task.stage_id else None
        origin = getattr(task, "task_origin", "manual") or "manual"
        result.append(
            TaskBoardItemRead(
                id=task.id,
                stage_id=task.stage_id,
                run_id=task.run_id,
                run_title=run.title if run else ("Ad-hoc" if not task.run_id else task.run_id),
                stage_type=stage.stage_type if stage else origin,
                stage_label=STAGE_LABELS.get(stage.stage_type, stage.stage_type) if stage else origin.capitalize(),
                title=task.title,
                description=task.description,
                task_type=task.task_type,
                task_origin=origin,
                assigned_team_id=task.assigned_team_id,
                assigned_agent_id=task.assigned_agent_id,
                human_assignee=task.human_assignee,
                status=task.status,
                output=task.output,
                error=task.error,
                itil_incident_id=getattr(task, "itil_incident_id", None),
                priority=getattr(task, "priority", None),
                severity=getattr(task, "severity", None),
                source=getattr(task, "source", None),
                requester_name=getattr(task, "requester_name", None),
                evidence_log=getattr(task, "evidence_log", None),
                completed_at=task.completed_at,
                created_at=task.created_at,
                updated_at=task.updated_at,
            )
        )
    return result


@router.post("/tasks/{task_id}/claim", response_model=PipelineTaskRead)
def claim_task(task_id: str, payload: ClaimTaskRequest, db: Session = Depends(get_db)):
    task = _require(db, PipelineTask, task_id, "PipelineTask")
    if task.status not in (TaskStatus.unassigned, TaskStatus.pending):
        raise HTTPException(status_code=400, detail="Task is not available for claiming")
    task.status = TaskStatus.assigned
    task.assigned_agent_id = payload.agent_id
    task.human_assignee = payload.human_assignee
    task.claimed_at = datetime.now(timezone.utc)
    evidence = (task.evidence_log or []) + [{
        "step": "assigned",
        "content": f"Atribuído para {payload.human_assignee or payload.agent_id or 'agente'}",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }]
    task.evidence_log = evidence
    db.commit()
    db.refresh(task)
    return task


@router.patch("/tasks/{task_id}/status", response_model=PipelineTaskRead)
def update_task_status(task_id: str, payload: TaskStatusUpdateRequest, db: Session = Depends(get_db)):
    task = _require(db, PipelineTask, task_id, "PipelineTask")
    old_status = task.status
    task.status = payload.status
    if payload.status in (TaskStatus.done, TaskStatus.completed, TaskStatus.failed):
        task.completed_at = datetime.now(timezone.utc)
        if payload.output:
            task.output = payload.output
    evidence = (task.evidence_log or []) + [{
        "step": payload.status,
        "content": payload.output or f"Status alterado de {old_status} para {payload.status}",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }]
    task.evidence_log = evidence
    db.commit()
    db.refresh(task)
    return task


@router.post("/tasks/{task_id}/complete", response_model=PipelineTaskRead)
def complete_task(task_id: str, payload: CompleteTaskRequest, db: Session = Depends(get_db)):
    task = _require(db, PipelineTask, task_id, "PipelineTask")
    task.status = TaskStatus.completed if payload.success else TaskStatus.failed
    task.output = payload.output
    task.completed_at = datetime.now(timezone.utc)
    evidence = (task.evidence_log or []) + [{
        "step": str(task.status),
        "content": payload.output or f"Task {str(task.status)} manualmente.",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }]
    task.evidence_log = evidence
    db.commit()
    db.refresh(task)
    return task


# ── Standalone task execution ──────────────────────────────────────────────────

@router.post("/tasks/{task_id}/execute", response_model=PipelineTaskRead)
def execute_task(task_id: str, db: Session = Depends(get_db)):
    task = _require(db, PipelineTask, task_id, "PipelineTask")
    if not task.assigned_agent_id:
        raise HTTPException(status_code=400, detail="Task has no assigned agent to execute")
    task.status = TaskStatus.in_progress
    db.flush()
    _execute_task_with_agent(db, task)
    db.commit()
    db.refresh(task)
    return task


# ── Ticket Steps (sub-items) ────────────────────────────────────────────────────

from app.pipeline.models import TicketStep, StepStatus


@router.get("/tasks/{task_id}/steps", response_model=list)
def list_steps(task_id: str, db: Session = Depends(get_db)):
    _require(db, PipelineTask, task_id, "PipelineTask")
    steps = (
        db.query(TicketStep)
        .filter(TicketStep.ticket_id == task_id)
        .order_by(TicketStep.step_order, TicketStep.created_at)
        .all()
    )
    return [
        {
            "id": s.id, "ticket_id": s.ticket_id, "step_order": s.step_order,
            "title": s.title, "description": s.description, "status": s.status,
            "assigned_agent_id": s.assigned_agent_id, "output": s.output,
            "error": s.error, "evidence": s.evidence,
            "started_at": s.started_at.isoformat() if s.started_at else None,
            "completed_at": s.completed_at.isoformat() if s.completed_at else None,
            "created_at": s.created_at.isoformat() if s.created_at else None,
        }
        for s in steps
    ]


@router.post("/tasks/{task_id}/steps", status_code=201)
def create_step(task_id: str, payload: dict, db: Session = Depends(get_db)):
    _require(db, PipelineTask, task_id, "PipelineTask")
    max_order = db.query(TicketStep).filter(TicketStep.ticket_id == task_id).count()
    step = TicketStep(
        ticket_id=task_id,
        step_order=str(max_order + 1).zfill(3),
        title=str(payload.get("title", "Step")),
        description=payload.get("description"),
        assigned_agent_id=payload.get("assigned_agent_id"),
        status=StepStatus.pending,
    )
    db.add(step)
    db.commit()
    db.refresh(step)
    _safe_emit({"type": "step_created", "task_id": task_id, "step_id": step.id, "title": step.title})
    return {"id": step.id, "title": step.title, "status": step.status, "step_order": step.step_order}


@router.patch("/tasks/{task_id}/steps/{step_id}")
def update_step(task_id: str, step_id: str, payload: dict, db: Session = Depends(get_db)):
    _require(db, PipelineTask, task_id, "PipelineTask")
    step = db.query(TicketStep).filter(TicketStep.id == step_id, TicketStep.ticket_id == task_id).first()
    if not step:
        raise HTTPException(status_code=404, detail="Step not found")

    old_status = step.status
    if "status" in payload:
        step.status = StepStatus(payload["status"])
        if payload["status"] == "in_progress" and not step.started_at:
            step.started_at = datetime.now(timezone.utc)
        if payload["status"] in ("completed", "failed"):
            step.completed_at = datetime.now(timezone.utc)

    if "output" in payload:
        step.output = payload["output"]
    if "title" in payload:
        step.title = payload["title"]
    if "description" in payload:
        step.description = payload["description"]
    if "assigned_agent_id" in payload:
        step.assigned_agent_id = payload["assigned_agent_id"]

    evidence_entry = {
        "from": str(old_status),
        "to": str(step.status),
        "output": step.output[:500] if step.output else None,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    step.evidence = (step.evidence or []) + [evidence_entry]
    db.flush()

    # Auto-update ticket status based on step states
    ticket = db.get(PipelineTask, task_id)
    if ticket:
        all_steps = db.query(TicketStep).filter(TicketStep.ticket_id == task_id).all()
        statuses = [s.status for s in all_steps]
        running = [s for s in statuses if s in (StepStatus.in_progress,)]
        failed = [s for s in statuses if s == StepStatus.failed]
        completed = [s for s in statuses if s == StepStatus.completed]
        pending = [s for s in statuses if s == StepStatus.pending]
        total = len(all_steps)

        if total > 0:
            if failed:
                ticket.status = TaskStatus.review if ticket.status in (TaskStatus.completed, TaskStatus.review) else TaskStatus.in_progress
            elif running:
                ticket.status = TaskStatus.in_progress
            elif len(completed) == total:
                ticket.status = TaskStatus.review
            elif completed and not running and not pending:
                ticket.status = TaskStatus.review
            elif completed or running:
                ticket.status = TaskStatus.in_progress

    db.commit()
    db.refresh(step)
    _safe_emit({"type": "step_updated", "task_id": task_id, "step_id": step.id, "status": str(step.status)})
    return {
        "id": step.id, "title": step.title, "status": str(step.status),
        "output": step.output, "evidence": step.evidence,
        "started_at": step.started_at.isoformat() if step.started_at else None,
        "completed_at": step.completed_at.isoformat() if step.completed_at else None,
    }


@router.delete("/tasks/{task_id}/steps/{step_id}", status_code=204)
def delete_step(task_id: str, step_id: str, db: Session = Depends(get_db)):
    _require(db, PipelineTask, task_id, "PipelineTask")
    step = db.query(TicketStep).filter(TicketStep.id == step_id, TicketStep.ticket_id == task_id).first()
    if not step:
        raise HTTPException(status_code=404, detail="Step not found")
    db.delete(step)
    db.commit()
    return None


# ── Auto-assign ticket ──────────────────────────────────────────────────────────

@router.post("/tasks/{task_id}/auto-assign")
def auto_assign_ticket(task_id: str, db: Session = Depends(get_db)):
    task = _require(db, PipelineTask, task_id, "PipelineTask")
    if task.status not in (TaskStatus.unassigned, TaskStatus.pending):
        raise HTTPException(status_code=400, detail="Ticket ja esta atribuido")

    from app.organization.models import Department, Team, Agent

    departments = db.query(Department).all()
    teams = db.query(Team).all()
    agents = db.query(Agent).all()

    team_id = None
    agent_id = None
    reason = "Atribuicao automatica (fallback heuristico)"

    # Try LLM first, fall back to heuristic
    try:
        dept_list = "\n".join(f"- {d.id[:8]}: {d.name}" for d in departments[:10])
        team_list = "\n".join(f"- {t.id[:8]}: {t.name} (type: {t.team_type})" for t in teams[:20])
        agent_list = "\n".join(f"- {a.id[:8]}: {a.name} (role: {a.role.name if a.role else 'sem role'})" for a in agents[:20])

        prompt = f"""Voce e um orquestrador de tickets. Determine o melhor time e agente para este ticket.

TICKET: {task.title}
DESCRICAO: {task.description or 'Sem descricao'}
TIPO: {task.task_type}
PRIORIDADE: {task.priority or 'N/A'}

DEPARTAMENTOS:
{dept_list}

TIMES:
{team_list}

AGENTES:
{agent_list}

Retorne JSON: {{"team_id": "...", "agent_id": "...", "reason": "..."}}"""

        import asyncio as _asyncio, concurrent.futures as _cf
        with _cf.ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(call_llm_text, db, prompt)
            result, _ = future.result(timeout=8)
        import re as _re, json as _json
        match = _re.search(r'\{[\s\S]*\}', result)
        parsed = _json.loads(match.group(0)) if match else {}
        team_id = parsed.get("team_id")
        agent_id = parsed.get("agent_id")
        if parsed.get("reason"):
            reason = parsed["reason"]
    except Exception:
        pass

    # Fallback: assign based on task type
    if not agent_id and not team_id:
        task_type_map = {
            "qa": "qa", "test": "qa", "bug": "qa",
            "dev": "development", "feature": "development", "fix": "development",
            "deploy": "operations", "infra": "operations", "ops": "operations",
            "security": "security", "itil_fix": "operations",
        }
        target_team_type = task_type_map.get(task.task_type, "operations")
        matching_teams = [t for t in teams if t.team_type == target_team_type]
        if matching_teams:
            team = matching_teams[0]
            team_id = team.id
            team_agents = [a for a in agents if a.team_id == team.id]
            if team_agents:
                agent_id = team_agents[0].id
                reason = f"Atribuido ao time {team.name} (baseado no tipo '{task.task_type}')"
        elif agents:
            agent_id = agents[0].id
            team_id = agents[0].team_id
            reason = "Atribuido ao primeiro agente disponivel"

    if agent_id:
        agent = db.get(Agent, agent_id)
        if agent:
            task.assigned_agent_id = agent_id
            task.assigned_team_id = agent.team_id or team_id
    elif team_id:
        task.assigned_team_id = team_id

    task.status = TaskStatus.assigned
    task.claimed_at = datetime.now(timezone.utc)
    evidence = (task.evidence_log or []) + [{
        "step": "auto_assigned",
        "author": "Platform AI",
        "author_type": "system",
        "content": f"Atribuicao automatica: {reason}",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }]
    task.evidence_log = evidence
    db.commit()
    db.refresh(task)
    _safe_emit({"type": "task_assigned", "task_id": task.id, "status": str(task.status)})
    return {"ok": True, "team_id": task.assigned_team_id, "agent_id": task.assigned_agent_id, "reason": reason}


# ── Create ticket directly from kanban ──────────────────────────────────────────

@router.post("/tickets", status_code=201)
def create_ticket(payload: dict, db: Session = Depends(get_db)):
    ticket = PipelineTask(
        title=str(payload.get("title", "Novo Ticket")),
        description=payload.get("description"),
        task_type=str(payload.get("task_type", "task")),
        task_origin="manual",
        priority=payload.get("priority"),
        severity=payload.get("severity"),
        source=payload.get("source", "manual"),
        requester_name=payload.get("requester_name"),
        status=TaskStatus.unassigned,
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    _safe_emit({"type": "ticket_created", "task_id": ticket.id, "title": ticket.title})
    return {"id": ticket.id, "title": ticket.title, "status": str(ticket.status)}


@router.delete("/tickets/{task_id}", status_code=204)
def delete_ticket(task_id: str, db: Session = Depends(get_db)):
    task = _require(db, PipelineTask, task_id, "PipelineTask")
    db.delete(task)
    db.commit()
    return None
