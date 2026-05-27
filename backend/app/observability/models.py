import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import Column, DateTime, ForeignKey, String, Text, JSON, Boolean, Integer, Float
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    actor_id: Mapped[str] = mapped_column(String, nullable=False) # Agent ID, User ID or "system"
    actor_type: Mapped[str] = mapped_column(String, nullable=False) # agent, user, system
    
    action: Mapped[str] = mapped_column(String, nullable=False) # e.g., "CREATE_AGENT", "EXECUTE_COMMAND"
    resource_type: Mapped[str] = mapped_column(String, nullable=False) # agent, host, budget, etc.
    resource_id: Mapped[str] = mapped_column(String, nullable=True)
    
    status: Mapped[str] = mapped_column(String, default="success") # success, failure, denied
    payload_json: Mapped[dict] = mapped_column(JSON, default=dict) # Details of the action
    
    ip_address: Mapped[str] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class SystemMetric(Base):
    __tablename__ = "system_metrics"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String, nullable=False) # cpu_usage, memory_usage, api_latency
    value: Mapped[float] = mapped_column(Float) # Can be a single float
    unit: Mapped[str] = mapped_column(String, nullable=True) # %, ms, MB
    
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class AgentMetric(Base):
    __tablename__ = "agent_metrics"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    agent_id: Mapped[str] = mapped_column(String, ForeignKey("agents.id"))
    
    tasks_completed: Mapped[int] = mapped_column(Integer, default=0)
    tokens_used: Mapped[int] = mapped_column(Integer, default=0)
    success_rate: Mapped[float] = mapped_column(Float, default=0.0) # 0.0 to 1.0
    
    period_start: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    period_end: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
