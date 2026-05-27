"""
Platform data injector for task prompts.

Detects what kind of platform data the task needs based on keywords in its
title/description/type, then fetches the real records from the database and
formats them as a Markdown section to inject into the agent prompt.

This prevents agents from hallucinating lists of projects, agents, pipelines, etc.
when the user asks "list my projects" or "who are the agents in the system?".
"""

import logging
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

# ─── keyword sets ────────────────────────────────────────────────────────────

_KW_PROJECTS      = {"projeto", "project", "projetos", "projects", "repositório", "codebase"}
_KW_AGENTS        = {"agente", "agent", "agentes", "agents", "assistente"}
_KW_TEAMS         = {"time", "team", "times", "teams", "departamento", "department"}
_KW_ORGANIZATION  = {"organização", "organization", "org", "empresa"}
_KW_PIPELINES     = {"pipeline", "pipelines", "run", "execução"}
_KW_TASKS         = {"task", "tarefa", "tasks", "tarefas", "board", "kanban"}
_KW_INCIDENTS     = {"incidente", "incident", "chamado", "ticket", "itil"}
_KW_APPROVALS     = {"aprovação", "approval", "aprovações", "approvals", "pending"}
_KW_BUDGET        = {"budget", "custo", "gasto", "orçamento", "cost"}
_KW_SCHEDULER     = {"scheduler", "job", "agendado", "schedule", "cron"}


def get_platform_data_context(db: Session, task) -> str:
    """
    Returns a Markdown section with real platform data relevant to this task.
    Returns "" if nothing relevant or all queries fail.
    """
    text = f"{getattr(task, 'task_type', '')} {getattr(task, 'title', '')} {getattr(task, 'description', '') or ''}".lower()
    words = set(text.split())

    sections: list[str] = []

    def _hit(kw_set: set) -> bool:
        return bool(kw_set & words) or any(kw in text for kw in kw_set)

    if _hit(_KW_PROJECTS):
        s = _fetch_projects(db)
        if s:
            sections.append(s)

    if _hit(_KW_AGENTS):
        s = _fetch_agents(db)
        if s:
            sections.append(s)

    if _hit(_KW_TEAMS) or _hit(_KW_ORGANIZATION):
        s = _fetch_org_structure(db)
        if s:
            sections.append(s)

    if _hit(_KW_PIPELINES):
        s = _fetch_pipelines(db)
        if s:
            sections.append(s)

    if _hit(_KW_TASKS):
        s = _fetch_recent_tasks(db)
        if s:
            sections.append(s)

    if _hit(_KW_INCIDENTS):
        s = _fetch_incidents(db)
        if s:
            sections.append(s)

    if _hit(_KW_APPROVALS):
        s = _fetch_approvals(db)
        if s:
            sections.append(s)

    if _hit(_KW_BUDGET):
        s = _fetch_budget(db)
        if s:
            sections.append(s)

    if _hit(_KW_SCHEDULER):
        s = _fetch_scheduler(db)
        if s:
            sections.append(s)

    if not sections:
        return ""

    header = "## Dados Reais da Plataforma (consultados agora)\n"
    return header + "\n\n".join(sections)


# ─── fetchers ────────────────────────────────────────────────────────────────

def _fetch_projects(db: Session) -> str:
    try:
        from app.projects.models import Project
        rows = db.query(Project).order_by(Project.created_at.desc()).limit(50).all()
        if not rows:
            return "### Projetos\nNenhum projeto cadastrado."
        lines = ["### Projetos Cadastrados\n| ID | Nome | Local Path | KB |",
                 "|----|----|----|----|"]
        for p in rows:
            kb = "✅" if p.repository_id else "—"
            path = p.local_path or "—"
            lines.append(f"| `{p.id[:8]}…` | {p.name} | `{path[:40]}` | {kb} |")
        return "\n".join(lines)
    except Exception as exc:
        logger.debug("_fetch_projects: %s", exc)
        return ""


def _fetch_agents(db: Session) -> str:
    try:
        from app.organization.models import Agent
        rows = db.query(Agent).limit(50).all()
        if not rows:
            return "### Agentes\nNenhum agente cadastrado."
        lines = ["### Agentes Cadastrados\n| ID | Nome | Papel | Modelo | Status |",
                 "|----|----|----|----|-----|"]
        for a in rows:
            role = a.role.name if a.role else "—"
            model = a.model_id or "—"
            lines.append(f"| `{a.id[:8]}…` | {a.name} | {role} | `{model}` | {a.status or 'active'} |")
        return "\n".join(lines)
    except Exception as exc:
        logger.debug("_fetch_agents: %s", exc)
        return ""


def _fetch_org_structure(db: Session) -> str:
    try:
        from app.organization.models import Department, Organization, Team
        orgs = db.query(Organization).limit(10).all()
        if not orgs:
            return ""
        lines = ["### Estrutura Organizacional"]
        for org in orgs:
            lines.append(f"\n**{org.name}** (`{org.id[:8]}…`)")
            depts = db.query(Department).filter(Department.organization_id == org.id).all()
            for dept in depts:
                lines.append(f"  - Departamento: {dept.name}")
                teams = db.query(Team).filter(Team.department_id == dept.id).all()
                for team in teams:
                    lines.append(f"    - Time: {team.name} (`{team.id[:8]}…`)")
        return "\n".join(lines)
    except Exception as exc:
        logger.debug("_fetch_org_structure: %s", exc)
        return ""


def _fetch_pipelines(db: Session) -> str:
    try:
        from app.pipeline.models import PipelineRun
        rows = db.query(PipelineRun).order_by(PipelineRun.created_at.desc()).limit(10).all()
        if not rows:
            return "### Pipelines\nNenhum pipeline cadastrado."
        lines = ["### Pipelines Recentes\n| ID | Título | Status | Estágio Atual |",
                 "|----|----|----|-----|"]
        for r in rows:
            lines.append(f"| `{r.id[:8]}…` | {r.title} | {r.status} | {r.current_stage or '—'} |")
        return "\n".join(lines)
    except Exception as exc:
        logger.debug("_fetch_pipelines: %s", exc)
        return ""


def _fetch_recent_tasks(db: Session) -> str:
    try:
        from app.pipeline.models import PipelineTask, TaskStatus
        rows = (
            db.query(PipelineTask)
            .filter(PipelineTask.status.in_([TaskStatus.pending, TaskStatus.in_progress]))
            .order_by(PipelineTask.created_at.desc())
            .limit(15)
            .all()
        )
        if not rows:
            return "### Tasks\nNenhuma task pendente/em andamento."
        lines = ["### Tasks Ativas\n| ID | Título | Tipo | Status |",
                 "|----|----|----|-----|"]
        for t in rows:
            lines.append(f"| `{t.id[:8]}…` | {t.title[:60]} | {t.task_type} | {t.status} |")
        return "\n".join(lines)
    except Exception as exc:
        logger.debug("_fetch_recent_tasks: %s", exc)
        return ""


def _fetch_incidents(db: Session) -> str:
    try:
        from app.itil.models import Incident, IncidentStatus
        rows = (
            db.query(Incident)
            .filter(Incident.status.in_([IncidentStatus.open, IncidentStatus.in_progress]))
            .order_by(Incident.created_at.desc())
            .limit(15)
            .all()
        )
        if not rows:
            return "### Incidentes ITIL\nNenhum incidente aberto."
        lines = ["### Incidentes ITIL Abertos\n| ID | Título | Prioridade | Severidade |",
                 "|----|----|----|-----|"]
        for i in rows:
            lines.append(f"| `{i.id[:8]}…` | {i.title[:60]} | {i.priority} | {i.severity} |")
        return "\n".join(lines)
    except Exception as exc:
        logger.debug("_fetch_incidents: %s", exc)
        return ""


def _fetch_approvals(db: Session) -> str:
    try:
        from app.human_approval.models import ApprovalRequest, ApprovalStatus
        rows = (
            db.query(ApprovalRequest)
            .filter(ApprovalRequest.status == ApprovalStatus.pending)
            .order_by(ApprovalRequest.created_at.desc())
            .limit(10)
            .all()
        )
        if not rows:
            return "### Aprovações\nNenhuma aprovação pendente."
        lines = ["### Aprovações Pendentes\n| ID | Ação | Risco | Solicitado por |",
                 "|----|----|----|-----|"]
        for a in rows:
            lines.append(f"| `{a.id[:8]}…` | {a.action_type} | {a.risk_level} | {a.requested_by} |")
        return "\n".join(lines)
    except Exception as exc:
        logger.debug("_fetch_approvals: %s", exc)
        return ""


def _fetch_budget(db: Session) -> str:
    try:
        from app.budget.models import BudgetEntry
        rows = db.query(BudgetEntry).order_by(BudgetEntry.created_at.desc()).limit(10).all()
        if not rows:
            return "### Budget\nNenhum registro de custo."
        total = sum(float(r.amount) for r in rows if r.amount)
        lines = [f"### Budget — últimas {len(rows)} entradas (total: ${total:.4f})\n| Agente | Modelo | Tokens | Custo |",
                 "|----|----|----|-----|"]
        for r in rows:
            lines.append(f"| {r.agent_name or '—'} | {r.model_id or '—'} | {r.total_tokens or 0} | ${float(r.amount or 0):.6f} |")
        return "\n".join(lines)
    except Exception as exc:
        logger.debug("_fetch_budget: %s", exc)
        return ""


def _fetch_scheduler(db: Session) -> str:
    try:
        from app.scheduler.models import ScheduledJob
        rows = db.query(ScheduledJob).filter(ScheduledJob.is_active == True).limit(15).all()
        if not rows:
            return "### Scheduler\nNenhum job ativo."
        lines = ["### Jobs Agendados Ativos\n| ID | Nome | Cron | Próxima Execução |",
                 "|----|----|----|-----|"]
        for j in rows:
            nxt = str(j.next_run_at)[:19] if j.next_run_at else "—"
            lines.append(f"| `{j.id[:8]}…` | {j.name} | `{j.cron_expression or '—'}` | {nxt} |")
        return "\n".join(lines)
    except Exception as exc:
        logger.debug("_fetch_scheduler: %s", exc)
        return ""
