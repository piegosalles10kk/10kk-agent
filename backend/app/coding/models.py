from datetime import datetime
from enum import StrEnum
from typing import Any, Optional
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, Enum, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class CodingProviderType(StrEnum):
    claude_code = "claude_code"
    codex_cli = "codex_cli"
    antigravity_bridge = "antigravity_bridge"
    ollama_local_coding = "ollama_local_coding"
    mcp_patch = "mcp_patch"
    custom_cli = "custom_cli"
    custom_api = "custom_api"


class CodingExecutionMode(StrEnum):
    local_cli = "local_cli"
    manual_bridge = "manual_bridge"
    external_workspace = "external_workspace"
    api = "api"
    mcp_tool = "mcp_tool"
    local_llm = "local_llm"


class CodingProviderStatus(StrEnum):
    active = "active"
    inactive = "inactive"
    error = "error"


class AgentSeniorityLevel(StrEnum):
    junior = "junior"
    mid = "mid"
    senior = "senior"
    tech_lead = "tech_lead"
    reviewer = "reviewer"
    release = "release"


class CodingRunStatus(StrEnum):
    created = "created"
    running = "running"
    awaiting_artifact_import = "awaiting_artifact_import"
    tests_running = "tests_running"
    ready_for_review = "ready_for_review"
    review_approved = "review_approved"
    review_rejected = "review_rejected"
    ready_for_qa = "ready_for_qa"
    failed = "failed"
    cancelled = "cancelled"


class CodingReviewStatus(StrEnum):
    approved = "approved"
    rejected = "rejected"
    needs_changes = "needs_changes"
    needs_human = "needs_human"


class CodingAgentProvider(Base):
    __tablename__ = "coding_agent_providers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    provider_type: Mapped[CodingProviderType] = mapped_column(Enum(CodingProviderType), nullable=False)
    execution_mode: Mapped[CodingExecutionMode] = mapped_column(
        Enum(CodingExecutionMode), default=CodingExecutionMode.local_cli, nullable=False
    )
    binary_path: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    base_url: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    config_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[CodingProviderStatus] = mapped_column(
        Enum(CodingProviderStatus), default=CodingProviderStatus.inactive, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_validated_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    capability: Mapped["CodingAgentCapability"] = relationship(
        back_populates="provider", cascade="all, delete-orphan", uselist=False
    )


class CodingAgentCapability(Base):
    __tablename__ = "coding_agent_capabilities"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    provider_id: Mapped[str] = mapped_column(ForeignKey("coding_agent_providers.id"), nullable=False)
    can_read_code: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    can_write_code: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    can_propose_patch: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    can_apply_patch: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    can_run_tests: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    can_run_commands: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    can_use_browser: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    can_create_pr: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    can_generate_artifacts: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    can_review_code: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    provider: Mapped[CodingAgentProvider] = relationship(back_populates="capability")


class ProgrammingTeamPolicy(Base):
    __tablename__ = "programming_team_policies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id"), nullable=False, unique=True)
    allowed_tools_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    default_review_required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    default_test_required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    allow_junior_local_models: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    allow_direct_apply: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    max_cost_per_task: Mapped[float] = mapped_column(Float, default=10.0, nullable=False)
    max_runtime_seconds: Mapped[int] = mapped_column(Integer, default=300, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)


class AgentCodingTool(Base):
    __tablename__ = "agent_coding_tools"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), nullable=False)
    coding_agent_provider_id: Mapped[str] = mapped_column(ForeignKey("coding_agent_providers.id"), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_tokens_per_run: Mapped[int] = mapped_column(Integer, default=50000, nullable=False)
    max_runtime_seconds: Mapped[int] = mapped_column(Integer, default=300, nullable=False)
    requires_review: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    requires_human_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)


class LocalCodingCapabilityLevel(StrEnum):
    basic = "basic"
    intermediate = "intermediate"
    advanced = "advanced"


class LocalCodingTaskComplexity(StrEnum):
    low = "low"
    medium = "medium"
    high = "high"


class LocalCodingModelProfile(Base):
    __tablename__ = "local_coding_model_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    llm_model_id: Mapped[str] = mapped_column(ForeignKey("llm_models.id"), nullable=False)
    provider_id: Mapped[str] = mapped_column(ForeignKey("coding_agent_providers.id"), nullable=False)
    model_name: Mapped[str] = mapped_column(String(160), nullable=False)
    coding_capability_level: Mapped[LocalCodingCapabilityLevel] = mapped_column(
        Enum(LocalCodingCapabilityLevel), default=LocalCodingCapabilityLevel.basic, nullable=False
    )
    recommended_seniority: Mapped[AgentSeniorityLevel] = mapped_column(
        Enum(AgentSeniorityLevel), default=AgentSeniorityLevel.junior, nullable=False
    )
    max_task_complexity: Mapped[LocalCodingTaskComplexity] = mapped_column(
        Enum(LocalCodingTaskComplexity), default=LocalCodingTaskComplexity.low, nullable=False
    )
    allowed_file_extensions_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    can_generate_tests: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    can_fix_bugs: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    can_refactor: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)


class AgentProgrammerProfile(Base):
    __tablename__ = "agent_programmer_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), nullable=False, unique=True)
    seniority_level: Mapped[AgentSeniorityLevel] = mapped_column(
        Enum(AgentSeniorityLevel), default=AgentSeniorityLevel.junior, nullable=False
    )
    can_apply_patch_directly: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    requires_review_always: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    preferred_provider_id: Mapped[str] = mapped_column(
        ForeignKey("coding_agent_providers.id"), nullable=True
    )
    escalate_to_agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)


class CodingAgentRun(Base):
    __tablename__ = "coding_agent_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    workflow_run_id: Mapped[str] = mapped_column(String(36), nullable=True)
    ticket_id: Mapped[str] = mapped_column(String(36), nullable=True)
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), nullable=True)
    provider_id: Mapped[str] = mapped_column(ForeignKey("coding_agent_providers.id"), nullable=True)
    repository_id: Mapped[str] = mapped_column(String(36), nullable=True)
    worktree_path: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    branch_name: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    status: Mapped[CodingRunStatus] = mapped_column(
        Enum(CodingRunStatus), default=CodingRunStatus.created, nullable=False
    )
    task_prompt: Mapped[str] = mapped_column(Text, default="", nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    stdout: Mapped[str] = mapped_column(Text, default="", nullable=False)
    stderr: Mapped[str] = mapped_column(Text, default="", nullable=False)
    exit_code: Mapped[int] = mapped_column(Integer, nullable=True)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    estimated_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    actual_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    @property
    def is_mock(self) -> bool:
        return False

    artifacts: Mapped[list["CodingAgentArtifact"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )
    diff: Mapped["CodingAgentDiff"] = relationship(
        back_populates="run", cascade="all, delete-orphan", uselist=False
    )
    reviews: Mapped[list["CodingReview"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )


class CodingAgentArtifact(Base):
    __tablename__ = "coding_agent_artifacts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    coding_agent_run_id: Mapped[str] = mapped_column(ForeignKey("coding_agent_runs.id"), nullable=False)
    artifact_type: Mapped[str] = mapped_column(
        String(50), default="diff", nullable=False
    )
    file_path: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    content: Mapped[str] = mapped_column(Text, default="", nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    run: Mapped[CodingAgentRun] = relationship(back_populates="artifacts")


class CodingAgentDiff(Base):
    __tablename__ = "coding_agent_diffs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    coding_agent_run_id: Mapped[str] = mapped_column(ForeignKey("coding_agent_runs.id"), nullable=False)
    diff_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    changed_files_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    additions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    deletions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    requires_review: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    review_status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)

    run: Mapped[CodingAgentRun] = relationship(back_populates="diff")


class CodingReview(Base):
    __tablename__ = "coding_reviews"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    coding_agent_run_id: Mapped[str] = mapped_column(ForeignKey("coding_agent_runs.id"), nullable=False)
    reviewer_agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), nullable=True)
    status: Mapped[CodingReviewStatus] = mapped_column(
        Enum(CodingReviewStatus), default=CodingReviewStatus.needs_changes, nullable=False
    )
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    risks_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    required_changes_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    approved_for_qa: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)

    run: Mapped[CodingAgentRun] = relationship(back_populates="reviews")


class CodingTaskAssignment(Base):
    __tablename__ = "coding_task_assignments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    ticket_id: Mapped[str] = mapped_column(String(36), nullable=True)
    assigned_agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), nullable=True)
    assigned_tool_id: Mapped[str] = mapped_column(ForeignKey("coding_agent_providers.id"), nullable=True)
    assignment_reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    estimated_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(20), default="low", nullable=False)
    complexity: Mapped[str] = mapped_column(String(20), default="low", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
