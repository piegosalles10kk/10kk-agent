"""
QA Workflow Orchestrator.

Phase 1 — fetch_roteiro(db, task):
  Looks up "Roteiro QA" in the platform project's KB.
  If not found, generates a default roteiro from the known module/API list and saves it.

Phase 2 — finalize_qa(db, task, agent_name, output):
  Reads [QA_RESULT:] and [QA_FAILURE:] markers from the agent's output.
  APROVADO → creates a pending Human ApprovalRequest.
  REPROVADO → creates one ITIL Incident per [QA_FAILURE:] marker.
  Uses db.flush() so the caller's commit picks everything up.
"""

import logging
import re

from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

_ROTEIRO_TITLE = "Roteiro QA"

_RESULT_MARKER = re.compile(r"\[QA_RESULT:\s*(APROVADO|REPROVADO)\]", re.IGNORECASE)
_FAILURE_MARKER = re.compile(
    r"\[QA_FAILURE:\s*titulo=([^|]+?)\s*\|\s*descricao=([^|]+?)\s*\|\s*prioridade=(p[0-3])\s*\|\s*severidade=(critical|high|medium|low)\s*\]",
    re.IGNORECASE | re.DOTALL,
)

# Static API test case catalogue (no HTTP calls — used only in roteiro generation)
_API_CASES = [
    ("GET",  "/health",                            200, "Health check geral"),
    ("GET",  "/settings",                          200, "Configurações da plataforma"),
    ("GET",  "/api/organizations",                 200, "Listar organizações"),
    ("GET",  "/api/organizations/INVALID_ID_000",  404, "Org inexistente → 404"),
    ("GET",  "/api/llm/models",                    200, "Listar modelos LLM"),
    ("GET",  "/api/llm/providers",                 200, "Listar providers LLM"),
    ("GET",  "/api/platform/settings",             200, "Configurações Platform AI"),
    ("GET",  "/api/platform/chat/messages",        200, "Histórico Platform AI"),
    ("GET",  "/api/pipelines",                     200, "Listar pipelines"),
    ("GET",  "/api/pipelines/tasks",               200, "Listar todas as tasks"),
    ("GET",  "/api/pipelines/tasks/pending",       200, "Tasks pendentes"),
    ("GET",  "/api/pipelines/tasks/board",         200, "Task Board"),
    ("GET",  "/api/pipelines/INVALID_RUN_000",     404, "Pipeline inexistente → 404"),
    ("POST", "/api/pipelines/tasks",               422, "POST task vazia → 422"),
    ("POST", "/api/pipelines",                     422, "POST pipeline vazio → 422"),
    ("GET",  "/api/projects",                      200, "Listar projetos"),
    ("GET",  "/api/projects/INVALID_PROJECT_000",  404, "Projeto inexistente → 404"),
    ("GET",  "/api/chat/threads",                  200, "Listar threads de chat"),
    ("GET",  "/api/scheduler/jobs",                200, "Listar jobs agendados"),
    ("GET",  "/api/rag/repositories",              200, "Listar repositórios RAG"),
    ("GET",  "/api/mcp/servers",                   200, "Listar servidores MCP"),
    ("GET",  "/api/observability/metrics/system",  200, "Métricas do sistema"),
    ("GET",  "/api/budget/entries",                200, "Entradas de budget"),
    ("GET",  "/api/browser-tests/plans",           200, "Planos QA Browser"),
    ("GET",  "/api/browser-tests/runs",            200, "Execuções QA Browser"),
]

_FRONTEND_MODULES = [
    ("command-center",  "Command Center"),
    ("platform-ai",     "Platform AI"),
    ("pipeline",        "Pipeline"),
    ("task-board",      "Task Board"),
    ("projects",        "Projects"),
    ("organization",    "Organization"),
    ("canvas",          "Canvas"),
    ("coding",          "Coding"),
    ("rag",             "RAG"),
    ("mcp",             "MCP"),
    ("qa-browser",      "QA Browser"),
    ("remote-ops",      "Remote Ops"),
    ("cyber",           "Cyber"),
    ("hiring",          "Hiring"),
    ("governance",      "Governance"),
    ("bi",              "BI"),
    ("teams-chats",     "Teams / Chats"),
    ("itil",            "ITIL"),
    ("scheduler",       "Scheduler"),
    ("budget",          "Budget"),
    ("human-approval",  "Human Approval"),
    ("settings",        "Settings"),
]


# ─── public API ───────────────────────────────────────────────────────────────

def fetch_roteiro(db: Session, task) -> str:
    """
    Returns the Roteiro QA content.
    Searches the platform project's KB for an existing "Roteiro QA" document.
    If not found, generates a default one from the known module list and saves it.
    """
    try:
        from app.projects.service import get_or_create_repo, save_document_to_kb
        from app.rag.models import RAGChunk, RAGDocument

        project = _find_platform_project(db)
        repo = get_or_create_repo(db, project)
        db.flush()

        roteiro_doc = (
            db.query(RAGDocument)
            .filter(
                RAGDocument.repository_id == repo.id,
                RAGDocument.filename.ilike(f"%{_ROTEIRO_TITLE}%"),
            )
            .first()
        )

        if roteiro_doc:
            chunks = sorted(
                db.query(RAGChunk).filter(RAGChunk.document_id == roteiro_doc.id).all(),
                key=lambda c: (c.metadata_json or {}).get("position", 0),
            )
            content = "\n".join(c.text_content for c in chunks)
            logger.info("QA workflow: Roteiro QA carregado da KB (%d chars)", len(content))
            return content

        # First run — generate and persist the default roteiro
        content = _build_default_roteiro()
        save_document_to_kb(db, repo, _ROTEIRO_TITLE, content)
        logger.info("QA workflow: Roteiro QA criado na KB do projeto")
        return content

    except Exception as exc:
        logger.warning("QA workflow: não foi possível carregar roteiro: %s", exc)
        return ""


def finalize_qa(db: Session, task, agent_name: str, output: str) -> dict:
    """
    Post-processes QA agent output.
    APROVADO  → closes open QA incidents with same run_id + creates ApprovalRequest.
    REPROVADO → one ITIL Incident per [QA_FAILURE:] marker with QA output as evidence.
    Uses db.flush() — caller must commit.
    """
    from datetime import datetime, timezone
    from app.human_approval.models import ApprovalRequest, ApprovalStatus, RiskLevel
    from app.itil.models import (
        Incident, IncidentComment, IncidentEvidence,
        IncidentPriority, IncidentSeverity, IncidentStatus,
    )

    m = _RESULT_MARKER.search(output)
    if not m:
        logger.info("QA workflow: nenhum [QA_RESULT:] encontrado — finalize ignorado")
        return {"status": None, "approval_id": None, "incidents": []}

    status = m.group(1).upper()
    run_id = str(task.run_id) if getattr(task, "run_id", None) else None

    if status == "APROVADO":
        # Auto-close open QA incidents from the same run that are now resolved
        resolved_count = 0
        if run_id:
            open_incidents = (
                db.query(Incident)
                .filter(Incident.workflow_run_id == run_id, Incident.status == IncidentStatus.open)
                .all()
            )
            for inc in open_incidents:
                inc.status = IncidentStatus.resolved
                inc.resolved_at = datetime.now(timezone.utc)
                db.add(IncidentComment(
                    incident_id=inc.id,
                    author_name=agent_name or "QA Agent",
                    author_type="agent",
                    content="✅ Chamado encerrado automaticamente: QA retestou e aprovou este item.",
                ))
                db.add(IncidentEvidence(
                    incident_id=inc.id,
                    submitted_by=agent_name or "QA Agent",
                    evidence_type="log",
                    title="Relatório QA — Reteste Aprovado",
                    content=output[:8000],
                ))
                resolved_count += 1
                logger.info("QA workflow: Incident %s auto-encerrado (reteste aprovado)", inc.id)

        approval = ApprovalRequest(
            action_type="qa_aprovado",
            description=f"QA concluído com sucesso — {task.title}",
            risk_level=RiskLevel.low,
            status=ApprovalStatus.pending,
            requested_by=(agent_name or "qa-agent")[:160],
            workflow_run_id=run_id,
        )
        db.add(approval)
        db.flush()
        logger.info("QA workflow: ApprovalRequest criado %s (auto-fechou %d incidents)", approval.id, resolved_count)
        return {"status": "APROVADO", "approval_id": approval.id, "incidents": []}

    # REPROVADO — one incident per failure marker with QA evidence attached
    incident_ids = []
    for fm in _FAILURE_MARKER.finditer(output):
        incident = Incident(
            title=fm.group(1).strip()[:160],
            description=fm.group(2).strip(),
            status=IncidentStatus.open,
            priority=_map_priority(fm.group(3).strip().lower()),
            severity=_map_severity(fm.group(4).strip().lower()),
            workflow_run_id=run_id,
            requester_name=agent_name or "QA Agent",
            source="qa",
        )
        db.add(incident)
        db.flush()
        # Attach QA report as evidence on the requester side
        db.add(IncidentEvidence(
            incident_id=incident.id,
            submitted_by=agent_name or "QA Agent",
            evidence_type="log",
            title="Relatório QA — Evidência da Falha",
            content=output[:8000],
        ))
        db.add(IncidentComment(
            incident_id=incident.id,
            author_name=agent_name or "QA Agent",
            author_type="agent",
            content=f"🔴 Falha detectada pelo QA automatizado.\n\n**Descrição:** {fm.group(2).strip()}\n\n**Prioridade:** {fm.group(3)} | **Severidade:** {fm.group(4)}",
        ))
        db.flush()
        incident_ids.append(incident.id)
        logger.info("QA workflow: Incident ITIL %s — %s", incident.id, incident.title)

    return {"status": "REPROVADO", "approval_id": None, "incidents": incident_ids}


def qa_prompt_suffix(has_evidence: bool) -> str:
    """Closing instruction block injected into QA agent prompts."""
    base = (
        "Com base nas evidências reais de API e browser acima e no roteiro de testes,"
        if has_evidence
        else "Com base no roteiro de testes,"
    )
    return (
        f"{base} analise os resultados com profundidade, identifique padrões, falhas e recomendações.\n\n"
        "OBRIGATÓRIO — inclua ao final da resposta:\n"
        "1. [QA_RESULT: APROVADO] se todos os critérios do roteiro foram atendidos, "
        "ou [QA_RESULT: REPROVADO] se houve falhas\n"
        "2. Para cada falha (uma por linha):\n"
        "   [QA_FAILURE: titulo=<titulo breve> | descricao=<detalhe do problema> "
        "| prioridade=p0|p1|p2|p3 | severidade=critical|high|medium|low]\n"
        "Referencie apenas os módulos REAIS da plataforma."
    )


# ─── internal helpers ─────────────────────────────────────────────────────────

def _find_platform_project(db: Session):
    from app.projects.models import Project

    project = db.query(Project).filter(Project.name.ilike("%platform%")).first()
    if not project:
        project = db.query(Project).filter(Project.name.ilike("%10kk%")).first()
    if not project:
        project = db.query(Project).first()
    if not project:
        from app.organization.models import Organization
        org = db.query(Organization).first()
        project = Project(
            name="10KK Platform",
            description="Projeto principal da plataforma 10KK AI Company OS",
            organization_id=org.id if org else None,
        )
        db.add(project)
        db.flush()
    return project


def _map_priority(p: str):
    from app.itil.models import IncidentPriority
    return {
        "p0": IncidentPriority.p0,
        "p1": IncidentPriority.p1,
        "p2": IncidentPriority.p2,
        "p3": IncidentPriority.p3,
    }.get(p, IncidentPriority.p2)


def _map_severity(s: str):
    from app.itil.models import IncidentSeverity
    return {
        "critical": IncidentSeverity.critical,
        "high":     IncidentSeverity.high,
        "medium":   IncidentSeverity.medium,
        "low":      IncidentSeverity.low,
    }.get(s, IncidentSeverity.medium)


def _build_default_roteiro() -> str:
    api_table = "\n".join(
        f"| `{m}` | `{p}` | {e} | {d} |"
        for m, p, e, d in _API_CASES
    )
    browser_table = "\n".join(
        f"| `{mid}` | {lbl} | Carrega sem erro JS/DOM crítico |"
        for mid, lbl in _FRONTEND_MODULES
    )

    return f"""# Roteiro de QA — 10KK AI Company OS

## Objetivo
Verificar a integridade funcional de todos os módulos da plataforma 10KK AI Company OS,
cobrindo o backend (API REST) e o frontend (React SPA — 22 módulos).

## Critérios Gerais de Aprovação
- Taxa de sucesso da API ≥ 95%
- Todos os 22 módulos do frontend carregam sem erro crítico
- Zero erros de console JavaScript (nível ERROR) nos módulos principais (Platform AI, Pipeline, Task Board)
- Latência média de API < 500ms
- Endpoints de erro retornam os status HTTP corretos (404, 422)
- Nenhum 500 onde se espera 200

## Suite de API — Endpoints a Testar

| Método | Endpoint | Status Esperado | Descrição |
|--------|----------|-----------------|-----------|
{api_table}

## Suite de Browser — Módulos Frontend a Testar

| ID | Módulo | Critério |
|----|--------|----------|
{browser_table}

## Critérios de Prioridade para Falhas
- **p0**: Plataforma inacessível, autenticação quebrada, perda de dados
- **p1**: Módulo crítico (Platform AI, Pipeline, Task Board, Organization) inoperante
- **p2**: Módulo secundário com falha parcial ou degradação
- **p3**: Problema cosmético, workaround disponível

## Critérios de Severidade
- **critical**: Segurança comprometida ou perda de dados
- **high**: Funcionalidade principal inoperante
- **medium**: Funcionalidade parcialmente degradada
- **low**: Cosmético ou impacto mínimo

## Saída Obrigatória do Agente QA
```
[QA_RESULT: APROVADO]   ← todos os critérios atendidos
[QA_RESULT: REPROVADO]  ← qualquer critério crítico falhou

Por cada item reprovado:
[QA_FAILURE: titulo=<titulo> | descricao=<detalhe> | prioridade=p0|p1|p2|p3 | severidade=critical|high|medium|low]
```
"""
