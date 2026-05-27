import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
import enum


class OnboardingStatus(str, enum.Enum):
    active = "active"
    completed = "completed"
    abandoned = "abandoned"


class BlueprintStatus(str, enum.Enum):
    draft = "draft"
    approved = "approved"
    rejected = "rejected"
    applied = "applied"


class BootstrapRunStatus(str, enum.Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"


class OnboardingSession(Base):
    __tablename__ = "onboarding_sessions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    status: Mapped[OnboardingStatus] = mapped_column(Enum(OnboardingStatus), default=OnboardingStatus.active)
    user_context: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    completed_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)

    messages: Mapped[list["OnboardingMessage"]] = relationship(back_populates="session", cascade="all, delete-orphan")
    blueprints: Mapped[list["CompanyBlueprint"]] = relationship(back_populates="session")


class OnboardingMessage(Base):
    __tablename__ = "onboarding_messages"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id: Mapped[str] = mapped_column(String, ForeignKey("onboarding_sessions.id"), nullable=False)
    role: Mapped[str] = mapped_column(String, nullable=False)  # user, assistant, system
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    session: Mapped[OnboardingSession] = relationship(back_populates="messages")


class CompanyBlueprint(Base):
    __tablename__ = "company_blueprints"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id: Mapped[str] = mapped_column(String, ForeignKey("onboarding_sessions.id"), nullable=True)
    status: Mapped[BlueprintStatus] = mapped_column(Enum(BlueprintStatus), default=BlueprintStatus.draft)
    org_name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    departments: Mapped[list] = mapped_column(JSON, default=list)
    goals: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    approved_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)

    session: Mapped["OnboardingSession"] = relationship(back_populates="blueprints")
    diagrams: Mapped[list["CompanyBlueprintDiagram"]] = relationship(back_populates="blueprint", cascade="all, delete-orphan")
    bootstrap_runs: Mapped[list["CompanyBootstrapRun"]] = relationship(back_populates="blueprint")


class CompanyBlueprintDiagram(Base):
    __tablename__ = "company_blueprint_diagrams"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    blueprint_id: Mapped[str] = mapped_column(String, ForeignKey("company_blueprints.id"), nullable=False)
    diagram_type: Mapped[str] = mapped_column(String, default="mermaid")  # mermaid, json, plantuml
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    blueprint: Mapped[CompanyBlueprint] = relationship(back_populates="diagrams")


class CompanyBootstrapRun(Base):
    __tablename__ = "company_bootstrap_runs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    blueprint_id: Mapped[str] = mapped_column(String, ForeignKey("company_blueprints.id"), nullable=False)
    status: Mapped[BootstrapRunStatus] = mapped_column(Enum(BootstrapRunStatus), default=BootstrapRunStatus.pending)
    entities_created: Mapped[dict] = mapped_column(JSON, default=dict)
    errors: Mapped[list] = mapped_column(JSON, default=list)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    blueprint: Mapped[CompanyBlueprint] = relationship(back_populates="bootstrap_runs")


class ModelOptimizationRun(Base):
    __tablename__ = "model_optimization_runs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id: Mapped[str] = mapped_column(String, ForeignKey("onboarding_sessions.id"), nullable=True)
    optimization_type: Mapped[str] = mapped_column(String, default="routing")  # routing, cost, performance
    before_config: Mapped[dict] = mapped_column(JSON, default=dict)
    after_config: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[BootstrapRunStatus] = mapped_column(Enum(BootstrapRunStatus), default=BootstrapRunStatus.pending)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
