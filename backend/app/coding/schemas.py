from datetime import datetime
from typing import Any, List, Optional

from pydantic import BaseModel, ConfigDict

from app.coding.models import (
    AgentSeniorityLevel,
    CodingExecutionMode,
    CodingProviderType,
    CodingProviderStatus,
    CodingReviewStatus,
    CodingRunStatus,
    LocalCodingCapabilityLevel,
    LocalCodingTaskComplexity,
)


# ─── CodingAgentProvider ────────────────────────────────────────────────────

class CodingAgentProviderCreate(BaseModel):
    name: str
    description: str = ""
    provider_type: CodingProviderType
    execution_mode: CodingExecutionMode = CodingExecutionMode.local_cli
    binary_path: str = ""
    base_url: str = ""
    config_json: dict = {}
    status: CodingProviderStatus = CodingProviderStatus.inactive
    is_active: bool = True


class CodingAgentProviderUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    provider_type: Optional[CodingProviderType] = None
    execution_mode: Optional[CodingExecutionMode] = None
    binary_path: Optional[str] = None
    base_url: Optional[str] = None
    config_json: Optional[dict] = None
    status: Optional[CodingProviderStatus] = None
    is_active: Optional[bool] = None


class CodingAgentCapabilityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    provider_id: str
    can_read_code: bool
    can_write_code: bool
    can_propose_patch: bool
    can_apply_patch: bool
    can_run_tests: bool
    can_run_commands: bool
    can_use_browser: bool
    can_create_pr: bool
    can_generate_artifacts: bool
    can_review_code: bool
    created_at: datetime


class CodingAgentProviderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: str
    provider_type: CodingProviderType
    execution_mode: CodingExecutionMode
    binary_path: str
    base_url: str
    config_json: dict
    status: CodingProviderStatus
    is_active: bool
    last_validated_at: Optional[datetime]
    created_at: datetime
    capability: Optional[CodingAgentCapabilityResponse] = None


# ─── CodingAgentCapability ───────────────────────────────────────────────────

class CodingAgentCapabilityCreate(BaseModel):
    provider_id: str
    can_read_code: bool = True
    can_write_code: bool = False
    can_propose_patch: bool = True
    can_apply_patch: bool = False
    can_run_tests: bool = False
    can_run_commands: bool = False
    can_use_browser: bool = False
    can_create_pr: bool = False
    can_generate_artifacts: bool = True
    can_review_code: bool = False


# ─── ProgrammingTeamPolicy ───────────────────────────────────────────────────

class ProgrammingTeamPolicyCreate(BaseModel):
    allowed_tools_json: List[str] = []
    default_review_required: bool = True
    default_test_required: bool = True
    allow_junior_local_models: bool = True
    allow_direct_apply: bool = False
    max_cost_per_task: float = 10.0
    max_runtime_seconds: int = 300


class ProgrammingTeamPolicyUpdate(BaseModel):
    allowed_tools_json: Optional[List[str]] = None
    default_review_required: Optional[bool] = None
    default_test_required: Optional[bool] = None
    allow_junior_local_models: Optional[bool] = None
    allow_direct_apply: Optional[bool] = None
    max_cost_per_task: Optional[float] = None
    max_runtime_seconds: Optional[int] = None


class ProgrammingTeamPolicyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    team_id: str
    allowed_tools_json: List[Any]
    default_review_required: bool
    default_test_required: bool
    allow_junior_local_models: bool
    allow_direct_apply: bool
    max_cost_per_task: float
    max_runtime_seconds: int
    created_at: datetime
    updated_at: Optional[datetime]


# ─── AgentCodingTool ─────────────────────────────────────────────────────────

class AgentCodingToolCreate(BaseModel):
    coding_agent_provider_id: str
    enabled: bool = True
    priority: int = 0
    max_tokens_per_run: int = 50000
    max_runtime_seconds: int = 300
    requires_review: bool = True
    requires_human_approval: bool = False


class AgentCodingToolUpdate(BaseModel):
    enabled: Optional[bool] = None
    priority: Optional[int] = None
    max_tokens_per_run: Optional[int] = None
    max_runtime_seconds: Optional[int] = None
    requires_review: Optional[bool] = None
    requires_human_approval: Optional[bool] = None


class AgentCodingToolResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    agent_id: str
    coding_agent_provider_id: str
    enabled: bool
    priority: int
    max_tokens_per_run: int
    max_runtime_seconds: int
    requires_review: bool
    requires_human_approval: bool
    created_at: datetime
    updated_at: Optional[datetime]


# ─── LocalCodingModelProfile ─────────────────────────────────────────────────

class LocalCodingModelProfileCreate(BaseModel):
    llm_model_id: str
    provider_id: str
    model_name: str
    coding_capability_level: LocalCodingCapabilityLevel = LocalCodingCapabilityLevel.basic
    recommended_seniority: AgentSeniorityLevel = AgentSeniorityLevel.junior
    max_task_complexity: LocalCodingTaskComplexity = LocalCodingTaskComplexity.low
    allowed_file_extensions_json: List[str] = []
    can_generate_tests: bool = False
    can_fix_bugs: bool = True
    can_refactor: bool = False
    is_enabled: bool = True


class LocalCodingModelProfileUpdate(BaseModel):
    model_name: Optional[str] = None
    coding_capability_level: Optional[LocalCodingCapabilityLevel] = None
    recommended_seniority: Optional[AgentSeniorityLevel] = None
    max_task_complexity: Optional[LocalCodingTaskComplexity] = None
    allowed_file_extensions_json: Optional[List[str]] = None
    can_generate_tests: Optional[bool] = None
    can_fix_bugs: Optional[bool] = None
    can_refactor: Optional[bool] = None
    is_enabled: Optional[bool] = None


class LocalCodingModelProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    llm_model_id: str
    provider_id: str
    model_name: str
    coding_capability_level: LocalCodingCapabilityLevel
    recommended_seniority: AgentSeniorityLevel
    max_task_complexity: LocalCodingTaskComplexity
    allowed_file_extensions_json: List[Any]
    can_generate_tests: bool
    can_fix_bugs: bool
    can_refactor: bool
    is_enabled: bool
    created_at: datetime
    updated_at: Optional[datetime]


# ─── AgentProgrammerProfile ──────────────────────────────────────────────────

class AgentProgrammerProfileCreate(BaseModel):
    seniority_level: AgentSeniorityLevel = AgentSeniorityLevel.junior
    can_apply_patch_directly: bool = False
    requires_review_always: bool = True
    preferred_provider_id: Optional[str] = None
    escalate_to_agent_id: Optional[str] = None


class AgentProgrammerProfileUpdate(BaseModel):
    seniority_level: Optional[AgentSeniorityLevel] = None
    can_apply_patch_directly: Optional[bool] = None
    requires_review_always: Optional[bool] = None
    preferred_provider_id: Optional[str] = None
    escalate_to_agent_id: Optional[str] = None


class AgentProgrammerProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    agent_id: str
    seniority_level: AgentSeniorityLevel
    can_apply_patch_directly: bool
    requires_review_always: bool
    preferred_provider_id: Optional[str]
    escalate_to_agent_id: Optional[str]
    created_at: datetime
    updated_at: Optional[datetime]


# ─── CodingAgentRun ──────────────────────────────────────────────────────────

class CodingAgentRunCreate(BaseModel):
    workflow_run_id: Optional[str] = None
    ticket_id: Optional[str] = None
    agent_id: Optional[str] = None
    provider_id: Optional[str] = None
    repository_id: Optional[str] = None
    branch_name: str = ""
    task_prompt: str = ""
    estimated_cost: float = 0.0


class CodingAgentRunComplete(BaseModel):
    stdout: str = ""
    stderr: str = ""
    exit_code: int = 0
    summary: str = ""
    actual_tokens: int = 0


class CodingAgentRunReject(BaseModel):
    reason: str


class CodingAgentRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workflow_run_id: Optional[str]
    ticket_id: Optional[str]
    agent_id: Optional[str]
    provider_id: Optional[str]
    repository_id: Optional[str]
    worktree_path: str
    branch_name: str
    status: CodingRunStatus
    task_prompt: str
    started_at: Optional[datetime]
    finished_at: Optional[datetime]
    stdout: str
    stderr: str
    exit_code: Optional[int]
    summary: str
    estimated_cost: float
    actual_tokens: int
    created_at: datetime
    is_mock: bool = False


class CodingAgentRunDetailResponse(CodingAgentRunResponse):
    artifacts: List["CodingAgentArtifactResponse"] = []
    diff: Optional["CodingAgentDiffResponse"] = None


# ─── CodingAgentArtifact ─────────────────────────────────────────────────────

class CodingAgentArtifactCreate(BaseModel):
    artifact_type: str = "diff"
    file_path: str = ""
    content: str = ""
    content_hash: str = ""
    metadata_json: dict = {}


class CodingAgentArtifactResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    coding_agent_run_id: str
    artifact_type: str
    file_path: str
    content: str
    content_hash: str
    metadata_json: dict
    created_at: datetime


# ─── CodingAgentDiff ─────────────────────────────────────────────────────────

class CodingAgentDiffCreate(BaseModel):
    diff_text: str = ""
    changed_files_json: List[str] = []
    additions: int = 0
    deletions: int = 0
    requires_review: bool = True


class CodingAgentDiffResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    coding_agent_run_id: str
    diff_text: str
    changed_files_json: List[Any]
    additions: int
    deletions: int
    requires_review: bool
    review_status: str
    created_at: datetime
    updated_at: Optional[datetime]


# ─── CodingReview ────────────────────────────────────────────────────────────

class CodingReviewCreate(BaseModel):
    reviewer_agent_id: Optional[str] = None
    status: CodingReviewStatus = CodingReviewStatus.needs_changes
    summary: str = ""
    risks_json: List[Any] = []
    required_changes_json: List[Any] = []


class CodingReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    coding_agent_run_id: str
    reviewer_agent_id: Optional[str]
    status: CodingReviewStatus
    summary: str
    risks_json: List[Any]
    required_changes_json: List[Any]
    approved_for_qa: bool
    created_at: datetime
    updated_at: Optional[datetime]


# ─── CodingTaskAssignment ────────────────────────────────────────────────────

class CodingTaskAssignmentCreate(BaseModel):
    ticket_id: Optional[str] = None
    assigned_agent_id: Optional[str] = None
    assigned_tool_id: Optional[str] = None
    assignment_reason: str = ""
    estimated_tokens: int = 0
    estimated_cost: float = 0.0
    risk_level: str = "low"
    complexity: str = "low"


class CodingTaskAssignmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    ticket_id: Optional[str]
    assigned_agent_id: Optional[str]
    assigned_tool_id: Optional[str]
    assignment_reason: str
    estimated_tokens: int
    estimated_cost: float
    risk_level: str
    complexity: str
    status: str
    created_at: datetime
    updated_at: Optional[datetime]


# ─── CodingToolRouter ────────────────────────────────────────────────────────

class CodingToolRouterRequest(BaseModel):
    ticket_id: Optional[str] = None
    repository_id: Optional[str] = None
    priority: str = "medium"
    risk: str = "low"
    complexity: str = "low"
    required_capabilities: List[str] = []


class CodingToolRouterResponse(BaseModel):
    recommended_agent_id: Optional[str]
    recommended_tool_id: Optional[str]
    fallback_agent_id: Optional[str]
    fallback_tool_id: Optional[str]
    reason: str
    estimated_tokens: int
    requires_review: bool
    requires_qa: bool


# Update forward references
CodingAgentRunDetailResponse.model_rebuild()
