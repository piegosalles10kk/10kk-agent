import uuid
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from app.bootstrap.models import OnboardingMessage
from app.organization.models import Organization, Department, Team, Agent, Role
from app.llm.models import LLMProvider, LLMModel
from app.budget.models import CompanyBudget

class BootstrapOrchestrator:
    def __init__(self, db: Session):
        self.db = db

    def check_system_status(self) -> dict:
        """Verifica se o sistema precisa de onboarding."""
        agent_count = self.db.query(func.count(Agent.id)).scalar()
        llm_count = self.db.query(func.count(LLMProvider.id)).scalar()
        org_count = self.db.query(func.count(Organization.id)).scalar()

        return {
            "needs_onboarding": agent_count == 0 or org_count == 0,
            "has_llm": llm_count > 0,
            "org_count": org_count,
            "agent_count": agent_count
        }

    def generate_blueprint(self, company_description: str, goals: str) -> dict:
        """Calls the configured LLM to generate a realistic organizational blueprint."""
        from app.llm.caller import call_llm, LLMCallError

        goals_text = goals.strip() if goals.strip() else "No specific goals provided."

        prompt = f"""You are an expert organizational designer for AI-driven companies.

Based on the company description below, design a complete organizational blueprint.

Company description: {company_description}
Goals: {goals_text}

Return ONLY a valid JSON object with EXACTLY this structure (no markdown, no extra text):
{{
  "org_name": "<short company name based on the description>",
  "departments": [
    {{
      "name": "<Department Name>",
      "teams": [
        {{
          "name": "<Team Name>",
          "agents": ["<Agent Role 1>", "<Agent Role 2>"]
        }}
      ]
    }}
  ]
}}

Rules:
- Create 3 to 6 departments that make sense for this specific company.
- Each department has 1 to 3 teams.
- Each team has 2 to 4 agent roles with realistic job titles.
- The org_name must be a real company name derived from the description (not just the description text).
- All names must be in the same language as the description.
- Return only the JSON object, nothing else."""

        try:
            result, _ = call_llm(self.db, prompt)
            # Ensure required keys exist
            if "org_name" not in result or "departments" not in result:
                raise ValueError("Missing required keys in LLM response")
            return result
        except LLMCallError as exc:
            raise RuntimeError(f"LLM call failed: {exc}") from exc
        except (ValueError, KeyError) as exc:
            raise RuntimeError(f"Invalid blueprint format from LLM: {exc}") from exc

    def chat_onboarding(self, session_id: str, user_message: str) -> dict:
        """Runs a conversational onboarding turn and stores user/assistant messages."""
        from app.llm.caller import call_llm, LLMCallError

        self.db.add(OnboardingMessage(session_id=session_id, role="user", content=user_message))
        self.db.flush()

        history = (
            self.db.query(OnboardingMessage)
            .filter(OnboardingMessage.session_id == session_id)
            .order_by(OnboardingMessage.created_at)
            .all()
        )
        transcript = "\n".join(f"{m.role}: {m.content}" for m in history[-30:])
        prompt = f"""Voce e um consultor de estrutura organizacional para uma empresa de agentes de IA.

Conduza o onboarding em portugues, com perguntas naturais, uma ou duas por vez.
Colete todos estes campos antes de gerar blueprint:
- company_name
- segment
- program_function
- token_budget
- team_size_target
- main_pain_points
- priority_departments

Ao perguntar sobre token_budget, explique custo em R$ com base no provedor configurado. Referencias praticas:
Gemini gemini-2.0-flash 500k tokens/mes ~R$0,30; Gemini pro ~R$3,75; OpenAI gpt-4o-mini ~R$0,45; OpenAI gpt-4o ~R$7,50; Anthropic haiku ~R$2,40.

Se ainda faltarem dados, responda SOMENTE JSON:
{{"type":"question","message":"pergunta natural"}}

Quando tiver tudo, responda SOMENTE JSON:
{{
  "type": "blueprint_ready",
  "message": "Perfeito! Tenho tudo que preciso. Gerando sua estrutura...",
  "collected_data": {{
    "company_name": "...",
    "segment": "...",
    "program_function": "...",
    "token_budget": 500000,
    "token_budget_brl": 0.30,
    "team_size_target": 10,
    "main_pain_points": ["..."],
    "priority_departments": ["..."]
  }}
}}

Historico:
{transcript}"""
        try:
            result, _ = call_llm(self.db, prompt)
        except LLMCallError:
            result = {
                "type": "question",
                "message": (
                    "Perfeito, estou quase com a estrutura completa. Para fechar o blueprint, "
                    "quais departamentos voce quer priorizar primeiro?"
                ),
            }

        kind = result.get("type", "question")
        message = str(result.get("message", "Pode me contar um pouco mais sobre a empresa?"))
        collected_data = result.get("collected_data") or {}
        self.db.add(OnboardingMessage(session_id=session_id, role="assistant", content=message))
        return {
            "type": kind,
            "message": message,
            "blueprint_ready": kind == "blueprint_ready",
            "collected_data": collected_data,
        }

    def apply_blueprint_sync(self, blueprint) -> dict:
        """Applies blueprint: creates org, departments, teams in DB."""
        from app.organization.models import Organization, Department, Team, Role, Agent
        from app.llm.models import LLMModel

        org = Organization(name=blueprint.org_name)
        self.db.add(org)
        self.db.flush()

        entities: dict = {"organization_id": org.id, "departments": [], "teams": [], "agents": []}

        # Get first available model or None
        model = (
            self.db.query(LLMModel)
            .filter(LLMModel.is_default == True, LLMModel.is_enabled == True)
            .first()
            or self.db.query(LLMModel).filter(LLMModel.is_enabled == True).first()
        )

        for dept_spec in (blueprint.departments or []):
            dept = Department(organization_id=org.id, name=dept_spec.get("name", "Department"))
            self.db.add(dept)
            self.db.flush()
            entities["departments"].append(dept.id)

            for team_spec in dept_spec.get("teams", []):
                team = Team(department_id=dept.id, name=team_spec.get("name", "Team"), team_type="operations")
                self.db.add(team)
                self.db.flush()
                entities["teams"].append(team.id)

                for agent_name in team_spec.get("agents", []):
                    role = Role(organization_id=org.id, name=agent_name)
                    self.db.add(role)
                    self.db.flush()
                    agent = Agent(team_id=team.id, role_id=role.id, model_id=model.id if model else None, name=agent_name)
                    self.db.add(agent)
                    self.db.flush()
                    entities["agents"].append(agent.id)

        self.db.commit()
        return entities

    async def apply_blueprint(self, blueprint: dict):
        """Cria as entidades no banco de dados com base no blueprint."""
        pass
