import enum
import uuid

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import relationship

from app.database import Base


class AgentSessionStatus(str, enum.Enum):
    active = "active"
    consensus = "consensus"
    escalated = "escalated"
    closed = "closed"


class AgentSession(Base):
    __tablename__ = "agent_sessions"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    topic = Column(String, nullable=False)
    goal = Column(String, nullable=False)
    context = Column(Text, nullable=True)
    status = Column(String, default=AgentSessionStatus.active, nullable=False)
    consensus_summary = Column(Text, nullable=True)
    organization_id = Column(String, ForeignKey("organizations.id"), nullable=True)
    pipeline_stage_id = Column(String, nullable=True)  # soft ref to pipeline_stages.id — no FK to break circular dep
    max_rounds = Column(Integer, default=5)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    participants = relationship("AgentSessionParticipant", back_populates="session", cascade="all, delete-orphan")
    messages = relationship("AgentSessionMessage", back_populates="session", order_by="AgentSessionMessage.created_at", cascade="all, delete-orphan")


class AgentSessionParticipant(Base):
    __tablename__ = "agent_session_participants"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id = Column(String, ForeignKey("agent_sessions.id"), nullable=False)
    agent_id = Column(String, ForeignKey("agents.id"), nullable=False)
    role_in_session = Column(String, default="participant")
    created_at = Column(DateTime, server_default=func.now())

    session = relationship("AgentSession", back_populates="participants")
    agent = relationship("Agent")


class AgentSessionMessage(Base):
    __tablename__ = "agent_session_messages"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id = Column(String, ForeignKey("agent_sessions.id"), nullable=False)
    sender_agent_id = Column(String, ForeignKey("agents.id"), nullable=True)
    sender_label = Column(String, nullable=False)
    content = Column(Text, nullable=False)
    round_number = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())

    session = relationship("AgentSession", back_populates="messages")
    sender_agent = relationship("Agent", foreign_keys=[sender_agent_id])
