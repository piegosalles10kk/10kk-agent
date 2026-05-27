"""
Autonomous task runner — polls pending tasks every 30s, executes via agent LLM,
and parses output for follow-up tasks using the marker:
  [NOVA TASK: agente=<name> | tipo=<type> | titulo=<title> | descricao=<desc>]
"""

import logging
import re
import threading
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

_thread: threading.Thread | None = None
_stop_event = threading.Event()

_TASK_MARKER = re.compile(
    r"\[NOVA TASK:\s*agente=([^|]+)\|?\s*tipo=([^|]+)\|?\s*titulo=([^|]+)\|?\s*descricao=([^\]]+)\]",
    re.IGNORECASE,
)


def _parse_follow_up_tasks(output: str) -> list[dict]:
    """Extract structured follow-up tasks from agent output."""
    tasks = []
    for match in _TASK_MARKER.finditer(output):
        tasks.append({
            "agent_name": match.group(1).strip(),
            "task_type": match.group(2).strip(),
            "title": match.group(3).strip(),
            "description": match.group(4).strip(),
        })
    return tasks


def _run_loop() -> None:
    from app.database import SessionLocal
    from app.llm.caller import LLMCallError, call_llm_text
    from app.organization.models import Agent
    from app.pipeline.models import PipelineTask, TicketStep, TaskStatus, StepStatus

    while not _stop_event.wait(30):
        try:
            db = SessionLocal()
            try:
                pending = (
                    db.query(PipelineTask)
                    .filter(
                        PipelineTask.status.in_([TaskStatus.assigned, TaskStatus.pending]),
                        PipelineTask.assigned_agent_id.isnot(None),
                    )
                    .limit(5)
                    .all()
                )

                # Also process ticket steps assigned to agents
                from app.pipeline.models import TicketStep, StepStatus
                pending_steps = (
                    db.query(TicketStep)
                    .filter(
                        TicketStep.status == StepStatus.in_progress,
                        TicketStep.assigned_agent_id.isnot(None),
                    )
                    .limit(5)
                    .all()
                )

                for task in pending:
                    agent = db.get(Agent, task.assigned_agent_id)
                    if not agent:
                        continue

                    logger.info("Task runner: executing task '%s' -> agent '%s'", task.title, agent.name)
                    role_name = agent.role.name if agent.role else "Agente"

                    old_status = task.status
                    task.status = TaskStatus.in_progress
                    evidence = (task.evidence_log or []) + [{
                        "step": "in_progress",
                        "author": agent.name,
                        "author_type": "agent",
                        "content": f"Agente {agent.name} iniciou execucao da task.",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }]
                    task.evidence_log = evidence

                    # Create initial step
                    planning_step = TicketStep(
                        ticket_id=task.id,
                        step_order="001",
                        title="Analise e Planejamento",
                        description="Agente analisa o contexto e planeja a execucao",
                        assigned_agent_id=agent.id,
                        status=StepStatus.in_progress,
                        started_at=datetime.now(timezone.utc),
                    )
                    db.add(planning_step)
                    db.commit()

                    from app.qa_browser.api_runner import is_qa_task as _is_qa_check
                    _is_qa = _is_qa_check(task.task_type, task.title, task.description or "")

                    # Unified agent context (platform + KB + MCP + RAG)
                    from app.pipeline.agent_context import build_agent_context
                    _agent_context = build_agent_context(db, task, agent)

                    # Real API + browser evidence for QA tasks
                    _qa_evidence = ""
                    if _is_qa:
                        try:
                            from app.qa_browser.api_runner import format_evidence as _fmt, run_platform_api_tests as _run_tests
                            _qa_evidence += "\n\n---\n## EVIDÊNCIA REAL DE TESTES DE API\n\n" + _fmt(_run_tests())
                        except Exception:
                            pass
                        try:
                            from app.qa_browser.browser_runner import format_browser_evidence as _fmt_br, run_frontend_tests as _run_br
                            _qa_evidence += "\n\n---\n## EVIDÊNCIA REAL DE TESTES DE BROWSER (Playwright)\n\n" + _fmt_br(_run_br())
                        except Exception:
                            pass

                    # Load (or generate) Roteiro QA from Projects KB
                    _roteiro_section = ""
                    if _is_qa:
                        try:
                            from app.qa_browser.qa_workflow import fetch_roteiro
                            _roteiro_content = fetch_roteiro(db, task)
                            if _roteiro_content:
                                _roteiro_section = "\n\n---\n## ROTEIRO DE TESTES (guia obrigatório)\n\n" + _roteiro_content
                        except Exception:
                            pass

                    if _is_qa:
                        try:
                            from app.qa_browser.qa_workflow import qa_prompt_suffix
                            _closing = qa_prompt_suffix(bool(_qa_evidence))
                        except Exception:
                            _closing = "Forneça uma análise completa em Markdown.\nReferencie os módulos REAIS da plataforma."
                    else:
                        _closing = (
                            "Forneça uma resposta completa e estruturada em Markdown com análises, conclusões e output concreto.\n"
                            "Se identificar problemas que requerem ação de outro agente:\n"
                            "[NOVA TASK: agente=<nome> | tipo=fix|review|test|feature | titulo=<titulo> | descricao=<desc>]\n"
                            "Referencie os módulos REAIS da plataforma."
                        )

                    prompt = f"""Você é {agent.name}, com o papel de {role_name}.

{_agent_context}

Execute a seguinte task com detalhes e profissionalismo. Sua resposta será a evidência oficial registrada na plataforma.

TÍTULO: {task.title}
TIPO: {task.task_type}
DESCRIÇÃO:
{task.description or 'Sem descrição adicional.'}{_qa_evidence}{_roteiro_section}

{_closing}"""

                    try:
                        result, _ = call_llm_text(db, prompt, model_id=agent.model_id)
                        task.status = TaskStatus.completed
                        task.completed_at = datetime.now(timezone.utc)
                        evidence = (task.evidence_log or []) + [{
                            "step": "completed",
                            "author": agent.name,
                            "author_type": "agent",
                            "content": "Task executada com sucesso pelo agente LLM.",
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        }]
                        task.evidence_log = evidence

                        # Complete planning step + create result step
                        db.query(TicketStep).filter(
                            TicketStep.ticket_id == task.id, TicketStep.step_order == "001"
                        ).update({"status": StepStatus.completed, "output": result[:3000], "completed_at": datetime.now(timezone.utc)})
                        result_step = TicketStep(
                            ticket_id=task.id,
                            step_order="002",
                            title="Resultado da Execucao",
                            description="Output gerado pelo agente LLM",
                            assigned_agent_id=agent.id,
                            status=StepStatus.completed,
                            output=result[:5000],
                            started_at=datetime.now(timezone.utc),
                            completed_at=datetime.now(timezone.utc),
                        )
                        db.add(result_step)
                    except LLMCallError as exc:
                        result = f"Erro ao executar task: {exc}"
                        task.status = TaskStatus.failed
                        task.error = result
                        evidence = (task.evidence_log or []) + [{
                            "step": "failed",
                            "author": agent.name,
                            "author_type": "agent",
                            "content": f"Falha na execucao: {exc}",
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        }]
                        task.evidence_log = evidence

                        # Mark planning step as failed
                        db.query(TicketStep).filter(
                            TicketStep.ticket_id == task.id, TicketStep.step_order == "001"
                        ).update({"status": StepStatus.failed, "error": str(exc), "completed_at": datetime.now(timezone.utc)})
                        error_step = TicketStep(
                            ticket_id=task.id,
                            step_order="002",
                            title="Falha na Execucao",
                            description=str(exc),
                            status=StepStatus.failed,
                            error=str(exc),
                            completed_at=datetime.now(timezone.utc),
                        )
                        db.add(error_step)

                    task.output = result
                    db.flush()

                    # QA post-processing: Human Approval (pass) or ITIL Incidents (fail)
                    if _is_qa:
                        try:
                            from app.qa_browser.qa_workflow import finalize_qa
                            finalize_qa(db, task, agent.name, result)
                        except Exception as exc:
                            logger.warning("QA finalize error: %s", exc)

                    # Parse and create follow-up tasks
                    follow_ups = _parse_follow_up_tasks(result)
                    for fu in follow_ups:
                        target_agent = _find_agent_by_name(db, fu["agent_name"])
                        new_task = PipelineTask(
                            stage_id=task.stage_id,
                            run_id=task.run_id,
                            title=fu["title"],
                            description=fu["description"],
                            task_type=fu["task_type"],
                            task_origin="platform_ai",
                            assigned_agent_id=target_agent.id if target_agent else None,
                            assigned_team_id=target_agent.team_id if target_agent else task.assigned_team_id,
                            status=TaskStatus.pending,
                        )
                        db.add(new_task)
                        logger.info(
                            "Task runner: created follow-up task '%s' → agent '%s'",
                            fu["title"],
                            fu["agent_name"],
                        )

                    db.commit()

                    # Process pending steps from ticket delegation (async agents)
                    for step in pending_steps:
                        try:
                            agent_obj = db.get(Agent, step.assigned_agent_id)
                            if not agent_obj:
                                continue
                            parent_task = db.get(PipelineTask, step.ticket_id)
                            task_title = parent_task.title if parent_task else step.title

                            from app.pipeline.agent_context import build_agent_context
                            _step_task = type("_StepTask", (), {"title": step.title, "description": step.description or "", "task_type": ""})()
                            _step_ctx = build_agent_context(db, _step_task, agent_obj)
                            prompt = f"""Voce e {agent_obj.name}, papel {agent_obj.role.name if agent_obj.role else 'Agente'}.

{_step_ctx}

Execute este passo de um ticket:

TICKET: {task_title}
PASSO: {step.title}
DESCRICAO: {step.description or 'Sem descricao'}

Retorne o resultado em Markdown."""

                            result, _ = call_llm_text(db, prompt, model_id=agent_obj.model_id)
                            step.status = StepStatus.completed
                            step.output = result[:5000]
                            step.completed_at = datetime.now(timezone.utc)
                            step.evidence = (step.evidence or []) + [{
                                "from": "in_progress", "to": "completed",
                                "output": result[:300],
                                "timestamp": datetime.now(timezone.utc).isoformat(),
                            }]
                            db.commit()
                            logger.info("Step runner: completed '%s' by '%s'", step.title, agent_obj.name)
                        except Exception as exc:
                            step.status = StepStatus.failed
                            step.error = str(exc)
                            step.completed_at = datetime.now(timezone.utc)
                            db.commit()
                            logger.warning("Step runner: failed '%s': %s", step.title, exc)

            finally:
                db.close()

        except Exception as exc:
            logger.warning("Task runner cycle error: %s", exc)


def _find_agent_by_name(db, name: str):
    from app.organization.models import Agent
    normalized = name.strip().lower()
    agents = db.query(Agent).all()
    return next(
        (
            a for a in agents
            if a.name.strip().lower() == normalized
            or normalized in a.name.strip().lower()
            or (a.role and normalized in a.role.name.strip().lower())
        ),
        None,
    )


def start() -> None:
    global _thread
    _stop_event.clear()
    _thread = threading.Thread(target=_run_loop, daemon=True, name="task-runner")
    _thread.start()
    logger.info("Task runner started — polling every 30s")


def stop() -> None:
    _stop_event.set()
