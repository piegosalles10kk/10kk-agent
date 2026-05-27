import enum
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Column, DateTime, Enum, ForeignKey, String, Text, JSON, Integer, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

class HiringStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    completed = "completed"

class AgentCandidate(Base):
    __tablename__ = "agent_candidates"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String, nullable=False)
    role: Mapped[str] = mapped_column(String, nullable=False)
    
    profile_data: Mapped[dict] = mapped_column(JSON, default=dict) # Skills, personality, etc.
    estimated_cost_score: Mapped[int] = mapped_column(Integer, default=50) # 0-100
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class HireRequest(Base):
    __tablename__ = "hire_requests"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    candidate_id: Mapped[str] = mapped_column(String, ForeignKey("agent_candidates.id"))
    
    justification: Mapped[str] = mapped_column(Text)
    status: Mapped[HiringStatus] = mapped_column(Enum(HiringStatus), default=HiringStatus.pending)
    
    requested_by: Mapped[str] = mapped_column(String, nullable=True) # Could be a Manager Agent ID
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    processed_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)

class FireRequest(Base):
    __tablename__ = "fire_requests"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    agent_id: Mapped[str] = mapped_column(String, ForeignKey("agents.id"))
    justification: Mapped[str] = mapped_column(Text)
    status: Mapped[HiringStatus] = mapped_column(Enum(HiringStatus), default=HiringStatus.pending)
    performance_data: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    processed_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)


class SuspensionStatus(str, enum.Enum):
    active = "active"
    lifted = "lifted"


class FactoryRunStatus(str, enum.Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"


class AgentSuspension(Base):
    __tablename__ = "agent_suspensions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    agent_id: Mapped[str] = mapped_column(String, ForeignKey("agents.id"), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    suspended_by: Mapped[str] = mapped_column(String, nullable=True)
    status: Mapped[SuspensionStatus] = mapped_column(Enum(SuspensionStatus), default=SuspensionStatus.active)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    lifted_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class DepartmentProposal(Base):
    __tablename__ = "department_proposals"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    proposed_by: Mapped[str] = mapped_column(String, nullable=True)
    status: Mapped[HiringStatus] = mapped_column(Enum(HiringStatus), default=HiringStatus.pending)
    headcount_target: Mapped[int] = mapped_column(Integer, default=1)
    budget_estimate: Mapped[float] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    decided_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)


class CapacityReport(Base):
    __tablename__ = "capacity_reports"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    department: Mapped[str] = mapped_column(String, nullable=True)
    agent_count_current: Mapped[int] = mapped_column(Integer, default=0)
    agent_count_needed: Mapped[int] = mapped_column(Integer, default=0)
    utilization_rate: Mapped[float] = mapped_column(Integer, default=0)  # 0-100
    notes: Mapped[str] = mapped_column(Text, nullable=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class BottleneckReport(Base):
    __tablename__ = "bottleneck_reports"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    department: Mapped[str] = mapped_column(String, nullable=True)
    bottleneck_type: Mapped[str] = mapped_column(String)  # overload, single_point_of_failure, skill_gap
    description: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String, default="medium")  # low, medium, high, critical
    affected_agents: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AgentFactoryRun(Base):
    __tablename__ = "agent_factory_runs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    template_name: Mapped[str] = mapped_column(String, nullable=False)
    config_json: Mapped[dict] = mapped_column(JSON, default=dict)
    agents_created: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[FactoryRunStatus] = mapped_column(Enum(FactoryRunStatus), default=FactoryRunStatus.pending)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
