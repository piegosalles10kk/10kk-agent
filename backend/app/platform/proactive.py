import asyncio
import json
import logging
import threading
import time
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.llm.caller import call_llm, model_supports_json
from app.llm.models import LLMModel
from app.organization.models import Organization
from app.platform.models import PlatformChatMessage
from app.platform.routes import (
    _ws,
    _org_context,
    _rag_context,
    _platform_saved_model_id,
    _platform_top_model_id
)

logger = logging.getLogger(__name__)

class ProactiveLoop:
    def __init__(self):
        self._thread = None
        self._stop_event = threading.Event()
        self._interval_seconds = 60

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_loop, daemon=True, name="ProactivePlatformAILoop")
        self._thread.start()
        logger.warning("Proactive Platform AI loop started.")

    def stop(self):
        self._stop_event.set()
        if self._thread:
            self._thread.join()
        logger.info("Proactive Platform AI loop stopped.")

    def _get_model_id(self, db: Session) -> str | None:
        return _platform_saved_model_id(db) or _platform_top_model_id(db)

    def _run_loop(self):
        while not self._stop_event.is_set():
            time.sleep(self._interval_seconds)
            if self._stop_event.is_set():
                break
            
            try:
                self._evaluate_platform_state()
            except Exception as exc:
                logger.error("Error in proactive AI loop: %s", exc)

    def _evaluate_platform_state(self):
        db = SessionLocal()
        try:
            organization = db.scalars(select(Organization).order_by(Organization.created_at)).first()
            if not organization:
                return

            # Check history to see if the user has been inactive for a while or if we just asked a question
            history = db.scalars(
                select(PlatformChatMessage)
                .where(PlatformChatMessage.organization_id == organization.id)
                .order_by(PlatformChatMessage.created_at.desc())
                .limit(10)
            ).all()

            if history:
                latest_msg = history[0]
                # If the last message was from the assistant and it's a question, don't spam.
                if latest_msg.role == "assistant" and ("?" in latest_msg.content):
                    return
                
                # If there are no user messages recently, we might still send an update,
                # but we should ensure we don't spam multiple assistant messages in a row without reason.
                consecutive_assistant = sum(1 for msg in history if msg.role == "assistant")
                if consecutive_assistant >= 3 and history[0].role == "assistant" and history[1].role == "assistant" and history[2].role == "assistant":
                    return

            model_id = self._get_model_id(db)
            if not model_id:
                return

            if not model_supports_json(db, model_id):
                # Proactive loop requires JSON outputs to safely parse "should_intervene".
                return

            # Gather some dynamic state elements
            from app.pipeline.models import PipelineTask, PipelineRun, PipelineStatus
            active_runs = db.scalars(select(PipelineRun).where(PipelineRun.status == PipelineStatus.running)).all()
            pending_tasks = db.scalars(select(PipelineTask).where(PipelineTask.status == "pending")).all()
            in_progress_tasks = db.scalars(select(PipelineTask).where(PipelineTask.status == "in_progress")).all()

            active_pipelines_str = "\n".join(f"- Pipeline {r.title} (Stage: {r.current_stage})" for r in active_runs) or "Nenhum pipeline ativo."
            tasks_str = f"Tarefas pendentes: {len(pending_tasks)}. Tarefas em progresso: {len(in_progress_tasks)}."

            recent_chat_str = "\n".join(f"[{msg.role.upper()}]: {msg.content}" for msg in reversed(history[:5])) if history else "Nenhum histórico recente."

            # Construct the background prompt
            prompt = f"""Você é a IA Gerente proativa da plataforma 10KK.
Você está rodando em background (segundo plano) monitorando a plataforma.
Sua função agora NÃO é responder diretamente a uma mensagem, mas sim decidir se HÁ ALGO NOVO E IMPORTANTE a ser comunicado ao usuário.

Contexto da Organização:
{_org_context(db, organization)}

Estado Atual de Execução:
{active_pipelines_str}
{tasks_str}

Histórico Recente do Chat (NÃO REPITA O QUE JÁ FOI DITO AQUI):
{recent_chat_str}

Regras para intervir (ser proativa):
1. Só inicie uma conversa se houver uma ATUALIZAÇÃO NOVA que o usuário deva saber (ex: um pipeline terminou, ou há tarefas paradas).
2. NUNCA REPITA informações que já foram ditas por você ou pelo usuário no "Histórico Recente do Chat". Se o estado não mudou significativamente, RETORNE should_intervene: false.
3. Se tudo estiver normal ou você não tiver nada novo a dizer, RETORNE should_intervene: false.
4. Não seja chata e não mande mensagens triviais como "está tudo bem".

Retorne EXATAMENTE JSON:
{{
    "should_intervene": true ou false,
    "message": "Sua mensagem para o usuário caso should_intervene seja true. (Se false, deixe vazio)"
}}
"""
            decision, _ = call_llm(db, prompt, model_id=model_id)

            if decision and decision.get("should_intervene"):
                message_content = decision.get("message", "").strip()
                if message_content:
                    assistant_msg = PlatformChatMessage(
                        organization_id=organization.id,
                        role="assistant",
                        content=message_content,
                        tokens_used=0
                    )
                    db.add(assistant_msg)
                    db.commit()
                    db.refresh(assistant_msg)
                    
                    # Transform to dict manually or use a schema representation
                    msg_dict = {
                        "id": assistant_msg.id,
                        "role": assistant_msg.role,
                        "content": assistant_msg.content,
                        "created_at": assistant_msg.created_at.isoformat() if assistant_msg.created_at else None,
                        "organization_id": assistant_msg.organization_id
                    }

                    # Broadcast the new message via WS so the frontend updates in real-time
                    _ws.emit({"type": "platform_chat_message", "message": msg_dict})
                    logger.info("Proactive message sent to chat.")

        finally:
            db.close()

proactive_loop = ProactiveLoop()
