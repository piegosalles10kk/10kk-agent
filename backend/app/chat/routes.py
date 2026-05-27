from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.chat.models import (
    AgentInstructionMemory,
    AgentPromptVersion,
    AgentTrainingMessage,
    AgentTrainingSession,
    ChatMessage,
    ChatMessageSender,
    ChatThread,
    TrainingMessageSender,
)
from app.chat.memory import maybe_store_chat_memory
from app.chat.schemas import (
    ChatMessageCreate,
    ChatMessageRead,
    ChatThreadCreate,
    ChatThreadRead,
    InstructionMemoryUpdate,
    PromptVersionRead,
    TrainingMessageCreate,
    TrainingMessageRead,
    TrainingSessionCreate,
    TrainingSessionRead,
)
from app.database import get_db
from app.llm.caller import LLMCallError, call_llm_text
from app.organization.models import Agent, AgentSupervisorEdge, Team

router = APIRouter(prefix="/api", tags=["chats"])


def require(db: Session, model, entity_id: str, name: str):
    entity = db.get(model, entity_id)
    if not entity:
        raise HTTPException(status_code=404, detail=f"{name} not found")
    return entity


@router.get("/chats", response_model=list[ChatThreadRead])
@router.get("/chat/threads", response_model=list[ChatThreadRead])
def list_chats(db: Session = Depends(get_db)):
    return db.scalars(select(ChatThread).order_by(ChatThread.created_at)).all()


@router.post("/chats", response_model=ChatThreadRead, status_code=201)
def create_chat(payload: ChatThreadCreate, db: Session = Depends(get_db)):
    if payload.target_agent_id:
        require(db, Agent, payload.target_agent_id, "Agent")
    if payload.target_team_id:
        require(db, Team, payload.target_team_id, "Team")
    thread = ChatThread(**payload.model_dump())
    db.add(thread)
    db.commit()
    db.refresh(thread)
    return thread


@router.get("/chats/{thread_id}/messages", response_model=list[ChatMessageRead])
def list_chat_messages(thread_id: str, db: Session = Depends(get_db)):
    require(db, ChatThread, thread_id, "Chat thread")
    return db.scalars(select(ChatMessage).where(ChatMessage.thread_id == thread_id).order_by(ChatMessage.created_at)).all()


@router.post("/chats/{thread_id}/messages", response_model=list[ChatMessageRead], status_code=201)
def create_chat_message(thread_id: str, payload: ChatMessageCreate, db: Session = Depends(get_db)):
    thread = require(db, ChatThread, thread_id, "Chat thread")
    message = ChatMessage(thread_id=thread_id, **payload.model_dump())
    db.add(message)
    db.flush()
    created = [message]
    if payload.sender_type == ChatMessageSender.user:
        sender_agent_id = None
        tokens_total = 0
        if thread.target_agent_id:
            agent = require(db, Agent, thread.target_agent_id, "Agent")
            sender_agent_id = agent.id
            organization = agent.team.department.organization
            role_name = agent.role.name if agent.role else "Agente"
            history = db.scalars(
                select(ChatMessage)
                .where(ChatMessage.thread_id == thread_id)
                .order_by(ChatMessage.created_at.desc())
                .limit(20)
            ).all()
            history_text = "\n".join(
                f"{item.sender_type.value}: {item.content}" for item in reversed(history)
            )
            prompt = f"""Voce e {agent.name}, um agente de IA com o papel de {role_name}.
Voce faz parte da organizacao {organization.name}.
Responda de forma profissional, objetiva e focada na sua area de responsabilidade.

Historico recente:
{history_text}

Responda a ultima mensagem do usuario."""
            try:
                reply_content, tokens_total = call_llm_text(db, prompt)
            except LLMCallError as exc:
                raise HTTPException(status_code=503, detail=str(exc))
        elif thread.target_team_id:
            team = require(db, Team, thread.target_team_id, "Team")
            prompt = f"""Voce representa a equipe {team.name}.
Responda a instrucao abaixo como uma equipe operacional profissional.

Instrucao: {payload.content}"""
            try:
                reply_content, tokens_total = call_llm_text(db, prompt)
            except LLMCallError as exc:
                raise HTTPException(status_code=503, detail=str(exc))
        else:
            try:
                reply_content, tokens = call_llm_text(db, f"Responda profissionalmente: {payload.content}")
            except LLMCallError as exc:
                raise HTTPException(status_code=503, detail=str(exc))
            tokens_total = tokens
        reply = ChatMessage(
            thread_id=thread_id,
            sender_type=ChatMessageSender.agent,
            sender_agent_id=sender_agent_id,
            content=reply_content,
            tokens_used=tokens_total,
        )
        db.add(reply)
        created.append(reply)
    db.commit()
    for item in created:
        db.refresh(item)
    all_messages = db.scalars(select(ChatMessage).where(ChatMessage.thread_id == thread_id).order_by(ChatMessage.created_at)).all()
    maybe_store_chat_memory(
        db,
        namespace=f"chat-thread:{thread_id}",
        messages=[(item.sender_type.value, item.content) for item in all_messages],
        metadata={"thread_id": thread_id, "target_agent_id": thread.target_agent_id, "target_team_id": thread.target_team_id},
    )
    db.commit()
    return created


@router.post("/agents/{agent_id}/training-sessions", response_model=TrainingSessionRead, status_code=201)
def create_training_session(agent_id: str, payload: TrainingSessionCreate, db: Session = Depends(get_db)):
    require(db, Agent, agent_id, "Agent")
    if payload.created_by_agent_id:
        require(db, Agent, payload.created_by_agent_id, "Trainer agent")
        edge = db.scalar(
            select(AgentSupervisorEdge).where(
                AgentSupervisorEdge.supervisor_agent_id == payload.created_by_agent_id,
                AgentSupervisorEdge.subordinate_agent_id == agent_id,
            )
        )
        if not edge:
            raise HTTPException(status_code=403, detail="Only a supervisor can train a subordinate")
    session = AgentTrainingSession(agent_id=agent_id, created_by_agent_id=payload.created_by_agent_id)
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


@router.post("/training-sessions/{session_id}/messages", response_model=TrainingMessageRead, status_code=201)
def create_training_message(session_id: str, payload: TrainingMessageCreate, db: Session = Depends(get_db)):
    require(db, AgentTrainingSession, session_id, "Training session")
    message = AgentTrainingMessage(session_id=session_id, **payload.model_dump())
    db.add(message)
    db.commit()
    db.refresh(message)
    return message


@router.post("/training-sessions/{session_id}/summarize", response_model=PromptVersionRead, status_code=201)
def summarize_training_session(session_id: str, db: Session = Depends(get_db)):
    session = require(db, AgentTrainingSession, session_id, "Training session")
    messages = db.scalars(
        select(AgentTrainingMessage).where(AgentTrainingMessage.session_id == session_id).order_by(AgentTrainingMessage.created_at)
    ).all()
    if not messages:
        raise HTTPException(status_code=400, detail="Training session has no messages")
    transcript = "\n".join(f"{message.sender_type.value}: {message.content}" for message in messages)
    prompt = f"""Crie um resumo estruturado desta sessao de treinamento de agente.
Inclua objetivos, instrucoes permanentes, limites, exemplos de comportamento e proximos ajustes.
Responda em portugues, pronto para ser usado como memoria/instrucao do agente.

Mensagens:
{transcript}"""
    try:
        summary, _ = call_llm_text(db, prompt)
    except LLMCallError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    next_version = (
        db.scalar(select(func.max(AgentPromptVersion.version)).where(AgentPromptVersion.agent_id == session.agent_id)) or 0
    ) + 1
    prompt_version = AgentPromptVersion(
        agent_id=session.agent_id,
        version=next_version,
        content=summary,
        source_session_id=session.id,
    )
    source = "supervisor" if session.created_by_agent_id else "user"
    memory = AgentInstructionMemory(
        agent_id=session.agent_id,
        source=source,
        content=summary,
        source_session_id=session.id,
    )
    session.status = "summarized"
    db.add(prompt_version)
    db.add(memory)
    db.commit()
    db.refresh(prompt_version)
    return prompt_version


@router.get("/agents/{agent_id}/prompt-versions", response_model=list[PromptVersionRead])
def list_prompt_versions(agent_id: str, db: Session = Depends(get_db)):
    require(db, Agent, agent_id, "Agent")
    return db.scalars(
        select(AgentPromptVersion).where(AgentPromptVersion.agent_id == agent_id).order_by(AgentPromptVersion.version)
    ).all()


@router.patch("/agents/{agent_id}/instruction-memory/{memory_id}")
def update_instruction_memory(agent_id: str, memory_id: str, payload: InstructionMemoryUpdate, db: Session = Depends(get_db)):
    require(db, Agent, agent_id, "Agent")
    memory = require(db, AgentInstructionMemory, memory_id, "Instruction memory")
    if memory.agent_id != agent_id:
        raise HTTPException(status_code=404, detail="Instruction memory not found")
    if memory.source == "supervisor":
        raise HTTPException(status_code=403, detail="Supervisor instructions are immutable")
    memory.content = payload.content
    db.commit()
    return {"ok": True}
