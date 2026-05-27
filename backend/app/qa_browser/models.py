import enum
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Column, DateTime, Enum, ForeignKey, String, Text, JSON, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

class TestRunStatus(str, enum.Enum):
    pending = "pending"
    running = "running"
    passed = "passed"
    failed = "failed"
    aborted = "aborted"

class BrowserTestPlan(Base):
    __tablename__ = "browser_test_plans"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(String, nullable=True)
    target_url: Mapped[str] = mapped_column(String, nullable=False)
    
    steps_json: Mapped[list[dict]] = mapped_column(JSON, default=list) # List of actions
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    runs = relationship("BrowserTestRun", back_populates="plan")

class BrowserTestRun(Base):
    __tablename__ = "browser_test_runs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    plan_id: Mapped[str] = mapped_column(String, ForeignKey("browser_test_plans.id"))
    agent_run_id: Mapped[str] = mapped_column(String, ForeignKey("agent_runs.id"), nullable=True)
    
    status: Mapped[TestRunStatus] = mapped_column(Enum(TestRunStatus), default=TestRunStatus.pending)
    
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    
    summary: Mapped[str] = mapped_column(Text, nullable=True)
    error_message: Mapped[str] = mapped_column(Text, nullable=True)
    
    plan = relationship("BrowserTestPlan", back_populates="runs")
    artifacts = relationship("BrowserArtifact", back_populates="run")

class BrowserArtifact(Base):
    __tablename__ = "browser_artifacts"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    run_id: Mapped[str] = mapped_column(String, ForeignKey("browser_test_runs.id"))
    
    artifact_type: Mapped[str] = mapped_column(String) # screenshot, video, log, network
    file_path: Mapped[str] = mapped_column(String)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    run = relationship("BrowserTestRun", back_populates="artifacts")
