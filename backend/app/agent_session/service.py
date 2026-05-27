from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent_session.models import AgentSession, AgentSessionMessage, AgentSessionStatus
from app.llm.caller import LLMCallError, call_llm_text
from app.pipeline.mcp_context import get_mcp_context


class AgentSessionService:
    def __init__(self, db: Session, ws_emit=None):
        self.db = db
        self._emit = ws_emit or (lambda e: None)

    def _add_message(self, session_id: str, agent_id, label: str, content: str, round_number: int = 0):
        msg = AgentSessionMessage(
            session_id=session_id,
            sender_agent_id=agent_id,
            sender_label=label,
            content=content,
            round_number=round_number,
        )
        self.db.add(msg)
        self.db.flush()
        return msg

    def _history_text(self, session_id: str) -> str:
        messages = self.db.scalars(
            select(AgentSessionMessage)
            .where(AgentSessionMessage.session_id == session_id)
            .order_by(AgentSessionMessage.created_at)
        ).all()
        return "\n".join(f"[{m.sender_label}]: {m.content}" for m in messages)

    def _consensus_summary(self, session: AgentSession) -> str:
        history = self._history_text(session.id)
        prompt = f"""Resuma o consenso atingido nesta sessao de trabalho colaborativo entre agentes.

Topico: {session.topic}
Objetivo: {session.goal}

Historico da sessao:
{history}

Escreva um resumo estruturado do que foi decidido/definido, em portugues, pronto para ser repassado ao proximo departamento."""
        try:
            summary, _ = call_llm_text(self.db, prompt)
            return summary
        except LLMCallError:
            return history[-2000:]

    def run(self, session: AgentSession) -> str:
        """
        Execute the multi-agent session autonomously.
        Returns the consensus summary or an escalation message.
        """
        participants = list(session.participants)
        if not participants:
            session.status = AgentSessionStatus.closed
            session.consensus_summary = "Sessao sem participantes."
            self.db.flush()
            return session.consensus_summary

        mcp_ctx = get_mcp_context(self.db)

        self._emit({"type": "session_start", "session": session.topic, "agents": [p.agent.name for p in participants]})
        self._add_message(session.id, None, "Platform AI",
                          f"Iniciando sessao.\nTopico: {session.topic}\nObjetivo: {session.goal}\n"
                          f"Contexto: {session.context or 'Sem contexto adicional.'}")

        for round_num in range(1, session.max_rounds + 1):
            self._emit({"type": "status", "text": f"Sessao '{session.topic}' — rodada {round_num}/{session.max_rounds}"})
            round_responses: list[tuple[str, str]] = []

            for participant in participants:
                agent = participant.agent
                self._emit({"type": "status", "text": f"{agent.name} contribuindo..."})
                history_text = self._history_text(session.id)
                other_names = [p.agent.name for p in participants if p.agent_id != agent.id]
                role_name = agent.role.name if agent.role else "Agente"

                mcp_section = f"\n\n---\n{mcp_ctx}" if mcp_ctx else ""

                prompt = f"""Voce e {agent.name}, {role_name}.
Voce esta em uma sessao de trabalho colaborativo com: {', '.join(other_names) or 'ninguem mais'}.

{_session_context}

Topico: {session.topic}
Objetivo: {session.goal}
{mcp_section}

Historico:
{history_text}

Contribua com sua visao especializada. Seja objetivo e colaborativo.

IMPORTANTE — use exatamente um destes prefixos na sua resposta:
- Se concorda com tudo e acha que chegamos a um consenso, comece com: [CONSENSO]
- Se tem duvidas que precisam de input humano, comece com: [DUVIDA]: <pergunta clara e concisa>
- Caso contrario, contribua normalmente sem prefixo especial."""

                try:
                    response, _ = call_llm_text(self.db, prompt, model_id=agent.model_id)
                except LLMCallError as exc:
                    response = f"Nao consegui processar: {str(exc)[:120]}"

                self._add_message(session.id, agent.id, agent.name, response, round_num)
                self._emit({"type": "agent_reply", "agent": agent.name, "content": response, "session": session.topic})
                round_responses.append((agent.name, response))

            consensus_votes = sum(1 for _, r in round_responses if r.strip().startswith("[CONSENSO]"))
            escalations = [
                (name, r.split("[DUVIDA]:", 1)[1].strip())
                for name, r in round_responses
                if "[DUVIDA]:" in r
            ]

            if escalations:
                question = "; ".join(f"{n}: {q}" for n, q in escalations)
                session.status = AgentSessionStatus.escalated
                self.db.flush()
                self._emit({"type": "session_escalated", "session": session.topic, "question": question})
                return f"DUVIDA: {question}"

            if consensus_votes >= len(participants):
                summary = self._consensus_summary(session)
                session.status = AgentSessionStatus.consensus
                session.consensus_summary = summary
                self.db.flush()
                self._emit({"type": "session_consensus", "session": session.topic, "summary": summary[:300]})
                return summary

        # Max rounds — partial summary
        summary = self._consensus_summary(session)
        session.status = AgentSessionStatus.closed
        session.consensus_summary = summary
        self.db.flush()
        self._emit({"type": "session_closed", "session": session.topic})
        return summary
