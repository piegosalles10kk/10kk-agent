from sqlalchemy.orm import Session

from app.coding.models import (
    AgentCodingTool,
    AgentProgrammerProfile,
    AgentSeniorityLevel,
    CodingAgentCapability,
    CodingAgentProvider,
    CodingTaskAssignment,
)
from app.organization.models import Agent


def recommend_coding_tool(
    db: Session,
    ticket_id: str,
    repository_id: str,
    priority: str,
    risk: str,
    complexity: str,
    required_capabilities: list[str],
) -> dict:
    """
    Seleciona o agente e ferramenta mais baratos capazes para a tarefa.

    Lógica:
    1. Se complexity=low e risk=low → preferir junior + ollama_local_coding
    2. Se complexity=medium → preferir mid + codex_cli
    3. Se complexity=high ou risk=high → preferir senior + claude_code
    4. Se "can_use_browser" in required_capabilities → preferir antigravity_bridge
    5. Sempre buscar fallback (próximo nível acima)
    6. Se não encontrar agentes, retornar resultado vazio com reason explicativa
    """

    # Mapeamento de complexidade + risco para senioridade preferida
    seniority_map = {
        ("low", "low"): AgentSeniorityLevel.junior,
        ("low", "medium"): AgentSeniorityLevel.mid,
        ("medium", "low"): AgentSeniorityLevel.mid,
        ("medium", "medium"): AgentSeniorityLevel.mid,
        ("high", "low"): AgentSeniorityLevel.senior,
        ("high", "medium"): AgentSeniorityLevel.senior,
        ("low", "high"): AgentSeniorityLevel.senior,
        ("medium", "high"): AgentSeniorityLevel.senior,
        ("high", "high"): AgentSeniorityLevel.senior,
    }

    # Provider preference por senioridade
    provider_type_map = {
        AgentSeniorityLevel.junior: "ollama_local_coding",
        AgentSeniorityLevel.mid: "codex_cli",
        AgentSeniorityLevel.senior: "claude_code",
        AgentSeniorityLevel.tech_lead: "claude_code",
    }

    if "can_use_browser" in required_capabilities:
        preferred_provider_type = "antigravity_bridge"
        preferred_seniority = AgentSeniorityLevel.senior
    else:
        preferred_seniority = seniority_map.get((complexity, risk), AgentSeniorityLevel.senior)
        preferred_provider_type = provider_type_map.get(preferred_seniority, "claude_code")

    # Buscar provider preferido ativo
    preferred_provider = (
        db.query(CodingAgentProvider)
        .filter(
            CodingAgentProvider.provider_type == preferred_provider_type,
            CodingAgentProvider.is_active == True,  # noqa: E712
        )
        .first()
    )

    # Buscar agente com perfil de programador e provider
    recommended_agent = None
    recommended_tool = None

    if preferred_provider:
        tool = (
            db.query(AgentCodingTool)
            .filter(
                AgentCodingTool.coding_agent_provider_id == preferred_provider.id,
                AgentCodingTool.enabled == True,  # noqa: E712
            )
            .first()
        )
        if tool:
            agent = db.query(Agent).filter(Agent.id == tool.agent_id).first()
            recommended_agent = agent
            recommended_tool = preferred_provider

    # Fallback: tentar próximos tipos na ordem
    fallback_types = ["codex_cli", "claude_code", "ollama_local_coding"]
    fallback_provider = None
    fallback_agent = None

    for ft in fallback_types:
        if ft == preferred_provider_type:
            continue
        fp = (
            db.query(CodingAgentProvider)
            .filter(
                CodingAgentProvider.provider_type == ft,
                CodingAgentProvider.is_active == True,  # noqa: E712
            )
            .first()
        )
        if fp:
            ft_tool = (
                db.query(AgentCodingTool)
                .filter(
                    AgentCodingTool.coding_agent_provider_id == fp.id,
                    AgentCodingTool.enabled == True,  # noqa: E712
                )
                .first()
            )
            if ft_tool:
                fallback_agent = db.query(Agent).filter(Agent.id == ft_tool.agent_id).first()
                fallback_provider = fp
                break

    requires_review = True
    requires_qa = True

    reason_parts = []
    if "can_use_browser" in required_capabilities:
        reason_parts.append("Tarefa requer browser, usando Antigravity Bridge.")
    elif complexity == "low" and risk == "low":
        reason_parts.append("Tarefa simples e de baixo risco. Modelo local reduz custo.")
    elif complexity == "medium":
        reason_parts.append("Tarefa média. Codex CLI equilibra custo e capacidade.")
    else:
        reason_parts.append("Tarefa complexa ou alto risco exige agente sênior e ferramenta robusta.")

    if not recommended_agent:
        reason_parts.append("Nenhum agente disponível para o perfil recomendado.")

    estimated_tokens = {"low": 12000, "medium": 40000, "high": 100000}.get(complexity, 20000)

    return {
        "recommended_agent_id": recommended_agent.id if recommended_agent else None,
        "recommended_tool_id": recommended_tool.id if recommended_tool else None,
        "fallback_agent_id": fallback_agent.id if fallback_agent else None,
        "fallback_tool_id": fallback_provider.id if fallback_provider else None,
        "reason": " ".join(reason_parts),
        "estimated_tokens": estimated_tokens,
        "requires_review": requires_review,
        "requires_qa": requires_qa,
    }
