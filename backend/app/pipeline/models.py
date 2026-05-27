import enum
import uuid

from sqlalchemy import Column, DateTime, ForeignKey, String, Text, func, JSON
from sqlalchemy.orm import relationship

from app.database import Base


class PipelineStatus(str, enum.Enum):
    pending = "pending"
    running = "running"
    waiting_human = "waiting_human"
    waiting_agent = "waiting_agent"
    completed = "completed"
    failed = "failed"


class PipelineStageType(str, enum.Enum):
    architecture = "architecture"
    arch_review = "arch_review"
    sprint_planning = "sprint_planning"
    development = "development"
    code_review = "code_review"
    qa = "qa"
    devops = "devops"
    itil_fix = "itil_fix"


class TaskStatus(str, enum.Enum):
    unassigned = "unassigned"
    pending = "pending"
    assigned = "assigned"
    claimed = "claimed"
    analyzing = "analyzing"
    in_progress = "in_progress"
    review = "review"
    done = "done"
    completed = "completed"
    failed = "failed"


class StepStatus(str, enum.Enum):
    pending = "pending"
    in_progress = "in_progress"
    completed = "completed"
    failed = "failed"
    skipped = "skipped"


TICKET_FLOW = [
    TaskStatus.unassigned,
    TaskStatus.assigned,
    TaskStatus.analyzing,
    TaskStatus.in_progress,
    TaskStatus.review,
    TaskStatus.completed,
]


SOFTWARE_PIPELINE_STAGES = [
    PipelineStageType.architecture,
    PipelineStageType.arch_review,
    PipelineStageType.sprint_planning,
    PipelineStageType.development,
    PipelineStageType.code_review,
    PipelineStageType.qa,
    PipelineStageType.devops,
]

STAGE_LABELS = {
    PipelineStageType.architecture: "Arquitetura",
    PipelineStageType.arch_review: "Revisão de Arquitetura",
    PipelineStageType.sprint_planning: "Planejamento de Sprint",
    PipelineStageType.development: "Desenvolvimento",
    PipelineStageType.code_review: "Code Review",
    PipelineStageType.qa: "QA",
    PipelineStageType.devops: "DevOps / Deploy",
    PipelineStageType.itil_fix: "Correção ITIL",
}


class PipelineRun(Base):
    __tablename__ = "pipeline_runs"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    title = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    pipeline_type = Column(String, default="software")
    current_stage = Column(String, nullable=True)
    status = Column(String, default=PipelineStatus.pending, nullable=False)
    accumulated_context = Column(Text, nullable=True)
    organization_id = Column(String, ForeignKey("organizations.id"), nullable=True)
    project_id = Column(String, ForeignKey("projects.id"), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    stages = relationship("PipelineStage", back_populates="run", order_by="PipelineStage.created_at", cascade="all, delete-orphan")


class PipelineStage(Base):
    __tablename__ = "pipeline_stages"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    run_id = Column(String, ForeignKey("pipeline_runs.id"), nullable=False)
    stage_type = Column(String, nullable=False)
    stage_order = Column(String, nullable=True)  # zero-padded int string for correct ordering
    status = Column(String, default=PipelineStatus.pending, nullable=False)
    assigned_team_id = Column(String, ForeignKey("teams.id"), nullable=True)
    session_id = Column(String, ForeignKey("agent_sessions.id"), nullable=True)
    result_summary = Column(Text, nullable=True)
    human_approval_required = Column(String, default="false")
    created_at = Column(DateTime, server_default=func.now())
    completed_at = Column(DateTime, nullable=True)

    run = relationship("PipelineRun", back_populates="stages")
    tasks = relationship("PipelineTask", back_populates="stage", order_by="PipelineTask.created_at", cascade="all, delete-orphan")


class PipelineTask(Base):
    __tablename__ = "pipeline_tasks"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    stage_id = Column(String, ForeignKey("pipeline_stages.id"), nullable=True)
    run_id = Column(String, ForeignKey("pipeline_runs.id"), nullable=True)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    task_type = Column(String, default="feature")
    task_origin = Column(String, default="manual", nullable=True)  # manual | platform_ai | pipeline
    assigned_team_id = Column(String, ForeignKey("teams.id"), nullable=True)
    assigned_agent_id = Column(String, ForeignKey("agents.id"), nullable=True)
    human_assignee = Column(String, nullable=True)
    project_id = Column(String, ForeignKey("projects.id"), nullable=True)
    status = Column(String, default=TaskStatus.unassigned, nullable=False)
    output = Column(Text, nullable=True)
    error = Column(Text, nullable=True)
    evidence_log = Column(JSON, default=list, nullable=True)
    itil_incident_id = Column(String, ForeignKey("incidents.id"), nullable=True)
    itil_change_id = Column(String, ForeignKey("change_requests.id"), nullable=True)
    priority = Column(String, nullable=True)
    severity = Column(String, nullable=True)
    source = Column(String, nullable=True)
    requester_name = Column(String, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    claimed_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)

    stage = relationship("PipelineStage", back_populates="tasks", foreign_keys=[stage_id])
    assigned_agent = relationship("Agent", foreign_keys=[assigned_agent_id])

    steps = relationship("TicketStep", back_populates="ticket", order_by="TicketStep.step_order", cascade="all, delete-orphan")


class TicketStep(Base):
    __tablename__ = "ticket_steps"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    ticket_id = Column(String, ForeignKey("pipeline_tasks.id"), nullable=False)
    step_order = Column(String, nullable=True)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String, default=StepStatus.pending, nullable=False)
    assigned_agent_id = Column(String, ForeignKey("agents.id"), nullable=True)
    output = Column(Text, nullable=True)
    error = Column(Text, nullable=True)
    evidence = Column(JSON, default=list, nullable=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    ticket = relationship("PipelineTask", back_populates="steps", foreign_keys=[ticket_id])
    assigned_agent = relationship("Agent", foreign_keys=[assigned_agent_id])
