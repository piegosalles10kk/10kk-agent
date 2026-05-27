from datetime import datetime
from pathlib import Path
import shlex
import subprocess
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.coding.models import (
    AgentCodingTool,
    AgentProgrammerProfile,
    CodingAgentArtifact,
    CodingAgentDiff,
    CodingAgentProvider,
    CodingAgentRun,
    CodingExecutionMode,
    CodingProviderType,
    CodingReview,
    CodingReviewStatus,
    CodingRunStatus,
    CodingTaskAssignment,
    LocalCodingModelProfile,
    ProgrammingTeamPolicy,
)
from app.coding.router_service import recommend_coding_tool
from app.coding.schemas import (
    AgentCodingToolCreate,
    AgentCodingToolResponse,
    AgentCodingToolUpdate,
    AgentProgrammerProfileCreate,
    AgentProgrammerProfileResponse,
    AgentProgrammerProfileUpdate,
    CodingAgentArtifactCreate,
    CodingAgentArtifactResponse,
    CodingAgentDiffCreate,
    CodingAgentDiffResponse,
    CodingAgentProviderCreate,
    CodingAgentProviderResponse,
    CodingAgentProviderUpdate,
    CodingAgentRunComplete,
    CodingAgentRunCreate,
    CodingAgentRunDetailResponse,
    CodingAgentRunReject,
    CodingAgentRunResponse,
    CodingReviewCreate,
    CodingReviewResponse,
    CodingTaskAssignmentResponse,
    CodingToolRouterRequest,
    CodingToolRouterResponse,
    LocalCodingModelProfileCreate,
    LocalCodingModelProfileResponse,
    LocalCodingModelProfileUpdate,
    ProgrammingTeamPolicyCreate,
    ProgrammingTeamPolicyResponse,
    ProgrammingTeamPolicyUpdate,
    CodingAgentCapabilityResponse,
)
from app.coding.models import CodingAgentCapability, CodingProviderStatus
from app.database import get_db
from app.organization.models import Agent, Team
from app.rag.models import Repository

router = APIRouter(prefix="/api", tags=["coding"])


def require_entity(db: Session, model, entity_id: str, name: str):
    entity = db.get(model, entity_id)
    if not entity:
        raise HTTPException(status_code=404, detail=f"{name} not found")
    return entity


# ─── Settings: Coding Agent Providers ────────────────────────────────────────

@router.get("/settings/coding-agents/providers", response_model=list[CodingAgentProviderResponse])
def list_coding_agent_providers(db: Session = Depends(get_db)):
    return db.scalars(select(CodingAgentProvider).order_by(CodingAgentProvider.created_at)).all()


@router.post("/settings/coding-agents/providers", response_model=CodingAgentProviderResponse, status_code=201)
def create_coding_agent_provider(payload: CodingAgentProviderCreate, db: Session = Depends(get_db)):
    provider = CodingAgentProvider(**payload.model_dump())
    db.add(provider)
    db.flush()
    # Auto-create default capabilities
    capability = CodingAgentCapability(provider_id=provider.id)
    db.add(capability)
    db.commit()
    db.refresh(provider)
    return provider


@router.get("/settings/coding-agents/providers/{provider_id}", response_model=CodingAgentProviderResponse)
def get_coding_agent_provider(provider_id: str, db: Session = Depends(get_db)):
    return require_entity(db, CodingAgentProvider, provider_id, "CodingAgentProvider")


@router.patch("/settings/coding-agents/providers/{provider_id}", response_model=CodingAgentProviderResponse)
def update_coding_agent_provider(
    provider_id: str, payload: CodingAgentProviderUpdate, db: Session = Depends(get_db)
):
    provider = require_entity(db, CodingAgentProvider, provider_id, "CodingAgentProvider")
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(provider, field, value)
    db.commit()
    db.refresh(provider)
    return provider


@router.delete("/settings/coding-agents/providers/{provider_id}", status_code=204)
def delete_coding_agent_provider(provider_id: str, db: Session = Depends(get_db)):
    provider = require_entity(db, CodingAgentProvider, provider_id, "CodingAgentProvider")
    db.delete(provider)
    db.commit()


@router.post("/settings/coding-agents/providers/{provider_id}/validate", response_model=CodingAgentProviderResponse)
def validate_coding_agent_provider(provider_id: str, db: Session = Depends(get_db)):
    provider = require_entity(db, CodingAgentProvider, provider_id, "CodingAgentProvider")
    provider.status = CodingProviderStatus.active
    provider.last_validated_at = datetime.utcnow()
    db.commit()
    db.refresh(provider)
    return provider


# ─── Settings: Local Coding Model Profiles ───────────────────────────────────

@router.get("/settings/coding-agents/local-models", response_model=list[LocalCodingModelProfileResponse])
def list_local_coding_model_profiles(db: Session = Depends(get_db)):
    return db.scalars(select(LocalCodingModelProfile).order_by(LocalCodingModelProfile.created_at)).all()


@router.post("/settings/coding-agents/local-models", response_model=LocalCodingModelProfileResponse, status_code=201)
def create_local_coding_model_profile(payload: LocalCodingModelProfileCreate, db: Session = Depends(get_db)):
    profile = LocalCodingModelProfile(**payload.model_dump())
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


@router.patch("/settings/coding-agents/local-models/{profile_id}", response_model=LocalCodingModelProfileResponse)
def update_local_coding_model_profile(
    profile_id: str, payload: LocalCodingModelProfileUpdate, db: Session = Depends(get_db)
):
    profile = require_entity(db, LocalCodingModelProfile, profile_id, "LocalCodingModelProfile")
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(profile, field, value)
    profile.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(profile)
    return profile


# ─── Programming Team Policies ───────────────────────────────────────────────

@router.post("/teams/{team_id}/programming-policy", response_model=ProgrammingTeamPolicyResponse, status_code=201)
def create_programming_team_policy(
    team_id: str, payload: ProgrammingTeamPolicyCreate, db: Session = Depends(get_db)
):
    require_entity(db, Team, team_id, "Team")
    existing = db.scalars(
        select(ProgrammingTeamPolicy).where(ProgrammingTeamPolicy.team_id == team_id)
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Policy already exists for this team")
    policy = ProgrammingTeamPolicy(team_id=team_id, **payload.model_dump())
    db.add(policy)
    db.commit()
    db.refresh(policy)
    return policy


@router.get("/teams/{team_id}/programming-policy", response_model=ProgrammingTeamPolicyResponse)
def get_programming_team_policy(team_id: str, db: Session = Depends(get_db)):
    require_entity(db, Team, team_id, "Team")
    policy = db.scalars(
        select(ProgrammingTeamPolicy).where(ProgrammingTeamPolicy.team_id == team_id)
    ).first()
    if not policy:
        raise HTTPException(status_code=404, detail="Programming policy not found for this team")
    return policy


@router.patch("/teams/{team_id}/programming-policy", response_model=ProgrammingTeamPolicyResponse)
def update_programming_team_policy(
    team_id: str, payload: ProgrammingTeamPolicyUpdate, db: Session = Depends(get_db)
):
    require_entity(db, Team, team_id, "Team")
    policy = db.scalars(
        select(ProgrammingTeamPolicy).where(ProgrammingTeamPolicy.team_id == team_id)
    ).first()
    if not policy:
        raise HTTPException(status_code=404, detail="Programming policy not found for this team")
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(policy, field, value)
    policy.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(policy)
    return policy


# ─── Agent Coding Tools ───────────────────────────────────────────────────────

@router.get("/agents/{agent_id}/coding-tools", response_model=list[AgentCodingToolResponse])
def list_agent_coding_tools(agent_id: str, db: Session = Depends(get_db)):
    require_entity(db, Agent, agent_id, "Agent")
    return db.scalars(
        select(AgentCodingTool).where(AgentCodingTool.agent_id == agent_id)
    ).all()


@router.post("/agents/{agent_id}/coding-tools", response_model=AgentCodingToolResponse, status_code=201)
def create_agent_coding_tool(
    agent_id: str, payload: AgentCodingToolCreate, db: Session = Depends(get_db)
):
    agent = require_entity(db, Agent, agent_id, "Agent")
    provider = require_entity(db, CodingAgentProvider, payload.coding_agent_provider_id, "CodingAgentProvider")

    # Check team policy if it exists
    team_policy = db.scalars(
        select(ProgrammingTeamPolicy).where(ProgrammingTeamPolicy.team_id == agent.team_id)
    ).first()
    if team_policy and team_policy.allowed_tools_json:
        allowed = team_policy.allowed_tools_json
        if provider.id not in allowed and provider.name not in allowed:
            raise HTTPException(
                status_code=400,
                detail="Provider not allowed by team policy. Add it to allowed_tools_json first.",
            )

    tool = AgentCodingTool(agent_id=agent_id, **payload.model_dump())
    db.add(tool)
    db.commit()
    db.refresh(tool)
    return tool


@router.patch("/agents/{agent_id}/coding-tools/{tool_id}", response_model=AgentCodingToolResponse)
def update_agent_coding_tool(
    agent_id: str, tool_id: str, payload: AgentCodingToolUpdate, db: Session = Depends(get_db)
):
    require_entity(db, Agent, agent_id, "Agent")
    tool = require_entity(db, AgentCodingTool, tool_id, "AgentCodingTool")
    if tool.agent_id != agent_id:
        raise HTTPException(status_code=404, detail="AgentCodingTool not found for this agent")
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(tool, field, value)
    tool.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(tool)
    return tool


@router.delete("/agents/{agent_id}/coding-tools/{tool_id}", status_code=204)
def delete_agent_coding_tool(agent_id: str, tool_id: str, db: Session = Depends(get_db)):
    require_entity(db, Agent, agent_id, "Agent")
    tool = require_entity(db, AgentCodingTool, tool_id, "AgentCodingTool")
    if tool.agent_id != agent_id:
        raise HTTPException(status_code=404, detail="AgentCodingTool not found for this agent")
    db.delete(tool)
    db.commit()


# ─── Agent Programmer Profile ─────────────────────────────────────────────────

@router.post("/agents/{agent_id}/programmer-profile", response_model=AgentProgrammerProfileResponse, status_code=201)
def create_agent_programmer_profile(
    agent_id: str, payload: AgentProgrammerProfileCreate, db: Session = Depends(get_db)
):
    require_entity(db, Agent, agent_id, "Agent")
    existing = db.scalars(
        select(AgentProgrammerProfile).where(AgentProgrammerProfile.agent_id == agent_id)
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Programmer profile already exists for this agent")
    profile = AgentProgrammerProfile(agent_id=agent_id, **payload.model_dump())
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


@router.get("/agents/{agent_id}/programmer-profile", response_model=AgentProgrammerProfileResponse)
def get_agent_programmer_profile(agent_id: str, db: Session = Depends(get_db)):
    require_entity(db, Agent, agent_id, "Agent")
    profile = db.scalars(
        select(AgentProgrammerProfile).where(AgentProgrammerProfile.agent_id == agent_id)
    ).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Programmer profile not found for this agent")
    return profile


@router.patch("/agents/{agent_id}/programmer-profile", response_model=AgentProgrammerProfileResponse)
def update_agent_programmer_profile(
    agent_id: str, payload: AgentProgrammerProfileUpdate, db: Session = Depends(get_db)
):
    require_entity(db, Agent, agent_id, "Agent")
    profile = db.scalars(
        select(AgentProgrammerProfile).where(AgentProgrammerProfile.agent_id == agent_id)
    ).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Programmer profile not found for this agent")
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(profile, field, value)
    profile.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(profile)
    return profile


# ─── Coding Agent Runs ────────────────────────────────────────────────────────

@router.post("/coding-agent-runs", response_model=CodingAgentRunResponse, status_code=201)
def create_coding_agent_run(payload: CodingAgentRunCreate, db: Session = Depends(get_db)):
    if payload.agent_id:
        require_entity(db, Agent, payload.agent_id, "Agent")
    if payload.provider_id:
        require_entity(db, CodingAgentProvider, payload.provider_id, "CodingAgentProvider")

    provider = require_entity(db, CodingAgentProvider, payload.provider_id, "CodingAgentProvider") if payload.provider_id else None
    repository = db.get(Repository, payload.repository_id) if payload.repository_id else None
    if payload.repository_id and not repository:
        raise HTTPException(status_code=404, detail="Repository not found")

    run_data = payload.model_dump()
    run = CodingAgentRun(**run_data)
    db.add(run)
    db.flush()

    branch = payload.branch_name or "feature/coding-task"
    run.worktree_path = repository.path if repository else f"worktrees/{run.id}/{branch}"
    run.branch_name = branch

    if not provider:
        run.status = CodingRunStatus.failed
        run.stderr = "No coding provider configured for this run."
        run.finished_at = datetime.utcnow()
    elif provider.execution_mode not in (CodingExecutionMode.local_cli, CodingExecutionMode.local_llm):
        run.status = CodingRunStatus.failed
        run.stderr = f"Execution mode {provider.execution_mode} is not executable by this runtime yet."
        run.finished_at = datetime.utcnow()
    elif not provider.binary_path:
        run.status = CodingRunStatus.failed
        run.stderr = "Coding provider has no binary_path configured."
        run.finished_at = datetime.utcnow()
    else:
        cwd = Path(repository.path if repository else ".")
        if not cwd.exists():
            run.status = CodingRunStatus.failed
            run.stderr = f"Repository/workspace path does not exist: {cwd}"
            run.finished_at = datetime.utcnow()
        else:
            args = shlex.split(provider.binary_path)
            if provider.provider_type in (CodingProviderType.custom_cli, CodingProviderType.codex_cli, CodingProviderType.claude_code):
                args.extend(shlex.split(provider.config_json.get("extra_args", "")))
                args.append(payload.task_prompt)
            run.status = CodingRunStatus.running
            run.started_at = datetime.utcnow()
            try:
                completed = subprocess.run(
                    args,
                    cwd=str(cwd),
                    capture_output=True,
                    text=True,
                    timeout=provider.config_json.get("timeout_seconds", 300),
                    check=False,
                )
                run.stdout = completed.stdout
                run.stderr = completed.stderr
                run.exit_code = completed.returncode
                run.status = CodingRunStatus.ready_for_review if completed.returncode == 0 else CodingRunStatus.failed
                run.summary = completed.stdout[-2000:] if completed.stdout else ""
            except FileNotFoundError as exc:
                run.status = CodingRunStatus.failed
                run.stderr = str(exc)
            except subprocess.TimeoutExpired as exc:
                run.status = CodingRunStatus.failed
                run.stderr = f"Provider timed out after {exc.timeout} seconds"
                run.stdout = exc.stdout or ""
            finally:
                run.finished_at = datetime.utcnow()

    db.commit()
    db.refresh(run)
    return run


@router.get("/coding-agent-runs", response_model=list[CodingAgentRunResponse])
def list_coding_agent_runs(
    agent_id: Optional[str] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
):
    query = select(CodingAgentRun).order_by(CodingAgentRun.created_at)
    if agent_id:
        query = query.where(CodingAgentRun.agent_id == agent_id)
    if status:
        query = query.where(CodingAgentRun.status == status)
    return db.scalars(query).all()


@router.get("/coding-agent-runs/{run_id}", response_model=CodingAgentRunDetailResponse)
def get_coding_agent_run(run_id: str, db: Session = Depends(get_db)):
    run = require_entity(db, CodingAgentRun, run_id, "CodingAgentRun")
    return run


@router.post("/coding-agent-runs/{run_id}/start", response_model=CodingAgentRunResponse)
def start_coding_agent_run(run_id: str, db: Session = Depends(get_db)):
    run = require_entity(db, CodingAgentRun, run_id, "CodingAgentRun")
    run.status = CodingRunStatus.running
    run.started_at = datetime.utcnow()
    db.commit()
    db.refresh(run)
    return run


@router.post("/coding-agent-runs/{run_id}/cancel", response_model=CodingAgentRunResponse)
def cancel_coding_agent_run(run_id: str, db: Session = Depends(get_db)):
    run = require_entity(db, CodingAgentRun, run_id, "CodingAgentRun")
    run.status = CodingRunStatus.cancelled
    run.finished_at = datetime.utcnow()
    db.commit()
    db.refresh(run)
    return run


@router.post("/coding-agent-runs/{run_id}/complete", response_model=CodingAgentRunResponse)
def complete_coding_agent_run(run_id: str, payload: CodingAgentRunComplete, db: Session = Depends(get_db)):
    run = require_entity(db, CodingAgentRun, run_id, "CodingAgentRun")
    run.stdout = payload.stdout
    run.stderr = payload.stderr
    run.exit_code = payload.exit_code
    run.summary = payload.summary
    run.actual_tokens = payload.actual_tokens
    run.finished_at = datetime.utcnow()
    run.status = CodingRunStatus.ready_for_review if payload.exit_code == 0 else CodingRunStatus.failed
    db.commit()
    db.refresh(run)
    return run


@router.get("/coding-agent-runs/{run_id}/diff", response_model=CodingAgentDiffResponse)
def get_coding_agent_run_diff(run_id: str, db: Session = Depends(get_db)):
    require_entity(db, CodingAgentRun, run_id, "CodingAgentRun")
    diff = db.scalars(
        select(CodingAgentDiff).where(CodingAgentDiff.coding_agent_run_id == run_id)
    ).first()
    if not diff:
        raise HTTPException(status_code=404, detail="Diff not found for this run")
    return diff


@router.post("/coding-agent-runs/{run_id}/diff", response_model=CodingAgentDiffResponse, status_code=201)
def create_coding_agent_run_diff(run_id: str, payload: CodingAgentDiffCreate, db: Session = Depends(get_db)):
    require_entity(db, CodingAgentRun, run_id, "CodingAgentRun")
    diff = CodingAgentDiff(coding_agent_run_id=run_id, **payload.model_dump())
    db.add(diff)
    db.commit()
    db.refresh(diff)
    return diff


@router.get("/coding-agent-runs/{run_id}/artifacts", response_model=list[CodingAgentArtifactResponse])
def list_coding_agent_run_artifacts(run_id: str, db: Session = Depends(get_db)):
    require_entity(db, CodingAgentRun, run_id, "CodingAgentRun")
    return db.scalars(
        select(CodingAgentArtifact).where(CodingAgentArtifact.coding_agent_run_id == run_id)
    ).all()


@router.post("/coding-agent-runs/{run_id}/artifacts", response_model=CodingAgentArtifactResponse, status_code=201)
def create_coding_agent_run_artifact(
    run_id: str, payload: CodingAgentArtifactCreate, db: Session = Depends(get_db)
):
    require_entity(db, CodingAgentRun, run_id, "CodingAgentRun")
    artifact = CodingAgentArtifact(coding_agent_run_id=run_id, **payload.model_dump())
    db.add(artifact)
    db.commit()
    db.refresh(artifact)
    return artifact


@router.post("/coding-agent-runs/{run_id}/review", response_model=CodingReviewResponse, status_code=201)
def create_coding_review(run_id: str, payload: CodingReviewCreate, db: Session = Depends(get_db)):
    require_entity(db, CodingAgentRun, run_id, "CodingAgentRun")
    if payload.reviewer_agent_id:
        require_entity(db, Agent, payload.reviewer_agent_id, "Reviewer Agent")
    review = CodingReview(coding_agent_run_id=run_id, **payload.model_dump())
    db.add(review)
    db.commit()
    db.refresh(review)
    return review


@router.post("/coding-agent-runs/{run_id}/approve-for-qa", response_model=CodingAgentRunResponse)
def approve_coding_agent_run_for_qa(run_id: str, db: Session = Depends(get_db)):
    run = require_entity(db, CodingAgentRun, run_id, "CodingAgentRun")
    run.status = CodingRunStatus.ready_for_qa

    # Update diff review status if exists
    diff = db.scalars(
        select(CodingAgentDiff).where(CodingAgentDiff.coding_agent_run_id == run_id)
    ).first()
    if diff:
        diff.review_status = "approved"
        diff.updated_at = datetime.utcnow()

    # Update most recent review approved_for_qa
    review = db.scalars(
        select(CodingReview)
        .where(CodingReview.coding_agent_run_id == run_id)
        .order_by(CodingReview.created_at.desc())
    ).first()
    if review:
        review.approved_for_qa = True
        review.status = CodingReviewStatus.approved
        review.updated_at = datetime.utcnow()

    db.commit()
    db.refresh(run)
    return run


@router.post("/coding-agent-runs/{run_id}/reject", response_model=CodingAgentRunResponse)
def reject_coding_agent_run(run_id: str, payload: CodingAgentRunReject, db: Session = Depends(get_db)):
    run = require_entity(db, CodingAgentRun, run_id, "CodingAgentRun")
    run.status = CodingRunStatus.review_rejected
    run.summary = payload.reason if not run.summary else f"{run.summary}\nRejection reason: {payload.reason}"
    run.finished_at = datetime.utcnow()
    db.commit()
    db.refresh(run)
    return run


# ─── Coding Tool Router ───────────────────────────────────────────────────────

@router.post("/coding-tool-router/recommend", response_model=CodingToolRouterResponse)
def recommend_tool(payload: CodingToolRouterRequest, db: Session = Depends(get_db)):
    result = recommend_coding_tool(
        db=db,
        ticket_id=payload.ticket_id or "",
        repository_id=payload.repository_id or "",
        priority=payload.priority,
        risk=payload.risk,
        complexity=payload.complexity,
        required_capabilities=payload.required_capabilities,
    )

    # Save assignment if we have a recommended agent
    if result["recommended_agent_id"]:
        assignment = CodingTaskAssignment(
            ticket_id=payload.ticket_id,
            assigned_agent_id=result["recommended_agent_id"],
            assigned_tool_id=result["recommended_tool_id"],
            assignment_reason=result["reason"],
            estimated_tokens=result["estimated_tokens"],
            risk_level=payload.risk,
            complexity=payload.complexity,
            status="pending",
        )
        db.add(assignment)
        db.commit()

    return CodingToolRouterResponse(**result)
