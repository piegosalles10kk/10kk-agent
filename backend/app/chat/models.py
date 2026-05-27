import enum
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class ChatThreadType(str, enum.Enum):
    operational = "operational"
    training = "training"


class ChatMessageSender(str, enum.Enum):
    user = "user"
    agent = "agent"
    system = "system"


class TrainingMessageSender(str, enum.Enum):
    user = "user"
    agent = "agent"
    supervisor = "supervisor"


class ChatThread(Base):
    __tablename__ = "chat_threads"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    title: Mapped[str] = mapped_column(String(160))
    thread_type: Mapped[ChatThreadType] = mapped_column(Enum(ChatThreadType), default=ChatThreadType.operational)
    target_agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), nullable=True)
    target_team_id: Mapped[str] = mapped_column(ForeignKey("teams.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    messages: Mapped[list["ChatMessage"]] = relationship(cascade="all, delete-orphan", order_by="ChatMessage.created_at")


class ChatParticipant(Base):
    __tablename__ = "chat_participants"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    thread_id: Mapped[str] = mapped_column(ForeignKey("chat_threads.id"))
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), nullable=True)
    user_label: Mapped[str] = mapped_column(String(160), default="human")


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    thread_id: Mapped[str] = mapped_column(ForeignKey("chat_threads.id"))
    sender_type: Mapped[ChatMessageSender] = mapped_column(Enum(ChatMessageSender))
    sender_agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), nullable=True)
    content: Mapped[str] = mapped_column(Text)
    tokens_used: Mapped[int] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class AgentTrainingSession(Base):
    __tablename__ = "agent_training_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"))
    created_by_agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="open")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    messages: Mapped[list["AgentTrainingMessage"]] = relationship(cascade="all, delete-orphan", order_by="AgentTrainingMessage.created_at")


class AgentTrainingMessage(Base):
    __tablename__ = "agent_training_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id: Mapped[str] = mapped_column(ForeignKey("agent_training_sessions.id"))
    sender_type: Mapped[TrainingMessageSender] = mapped_column(Enum(TrainingMessageSender))
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class AgentPromptVersion(Base):
    __tablename__ = "agent_prompt_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"))
    version: Mapped[int] = mapped_column(Integer)
    content: Mapped[str] = mapped_column(Text)
    source_session_id: Mapped[str] = mapped_column(ForeignKey("agent_training_sessions.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class AgentInstructionMemory(Base):
    __tablename__ = "agent_instruction_memory"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"))
    source: Mapped[str] = mapped_column(String(32), default="user")
    content: Mapped[str] = mapped_column(Text)
    source_session_id: Mapped[str] = mapped_column(ForeignKey("agent_training_sessions.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
