from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.policy.models import (
    AgentPermission, ApprovalPolicy, GlobalPolicy,
    Permission, PolicyCheck, PolicyRule, SensitiveAction,
)
from app.policy.schemas import (
    AgentPermissionCreate, AgentPermissionResponse,
    ApprovalPolicyCreate, ApprovalPolicyResponse,
    GlobalPolicyCreate, GlobalPolicyResponse,
    PermissionCreate, PermissionResponse,
    PolicyCheckCreate, PolicyCheckResponse,
    PolicyRuleCreate, PolicyRuleResponse,
    SensitiveActionCreate, SensitiveActionResponse,
)

router = APIRouter(prefix="/api/policies", tags=["policies"])


# --- Global Policies ---

@router.get("", response_model=list[GlobalPolicyResponse])
def list_policies(db: Session = Depends(get_db)):
    return db.query(GlobalPolicy).order_by(GlobalPolicy.created_at.desc()).all()


@router.post("", response_model=GlobalPolicyResponse, status_code=201)
def create_policy(data: GlobalPolicyCreate, db: Session = Depends(get_db)):
    policy = GlobalPolicy(**data.model_dump())
    db.add(policy)
    db.commit()
    db.refresh(policy)
    return policy


@router.get("/{policy_id}", response_model=GlobalPolicyResponse)
def get_policy(policy_id: str, db: Session = Depends(get_db)):
    policy = db.query(GlobalPolicy).filter(GlobalPolicy.id == policy_id).first()
    if not policy:
        raise HTTPException(status_code=404, detail="Policy not found")
    return policy


@router.patch("/{policy_id}/toggle", response_model=GlobalPolicyResponse)
def toggle_policy(policy_id: str, db: Session = Depends(get_db)):
    policy = db.query(GlobalPolicy).filter(GlobalPolicy.id == policy_id).first()
    if not policy:
        raise HTTPException(status_code=404, detail="Policy not found")
    policy.is_active = not policy.is_active
    db.commit()
    db.refresh(policy)
    return policy


# --- Policy Rules ---

@router.get("/{policy_id}/rules", response_model=list[PolicyRuleResponse])
def list_rules(policy_id: str, db: Session = Depends(get_db)):
    policy = db.query(GlobalPolicy).filter(GlobalPolicy.id == policy_id).first()
    if not policy:
        raise HTTPException(status_code=404, detail="Policy not found")
    return db.query(PolicyRule).filter(PolicyRule.policy_id == policy_id).order_by(PolicyRule.priority.desc()).all()


@router.post("/{policy_id}/rules", response_model=PolicyRuleResponse, status_code=201)
def create_rule(policy_id: str, data: PolicyRuleCreate, db: Session = Depends(get_db)):
    policy = db.query(GlobalPolicy).filter(GlobalPolicy.id == policy_id).first()
    if not policy:
        raise HTTPException(status_code=404, detail="Policy not found")
    rule = PolicyRule(policy_id=policy_id, **data.model_dump())
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


# --- Policy Checks ---

@router.post("/{policy_id}/check", response_model=PolicyCheckResponse, status_code=201)
def run_policy_check(policy_id: str, data: PolicyCheckCreate, db: Session = Depends(get_db)):
    policy = db.query(GlobalPolicy).filter(GlobalPolicy.id == policy_id).first()
    if not policy:
        raise HTTPException(status_code=404, detail="Policy not found")

    # Evaluate rules in priority order
    rules = db.query(PolicyRule).filter(PolicyRule.policy_id == policy_id).order_by(PolicyRule.priority.desc()).all()
    result = "allow"
    for rule in rules:
        cond = rule.condition
        # Simple evaluation: check if action_type matches
        if cond.get("action_type") and cond["action_type"] == data.action_type:
            result = rule.action
            break
        if cond.get("risk_level") and cond["risk_level"] == data.context.get("risk_level"):
            result = rule.action
            break

    if not rules and not policy.is_active:
        result = "deny"

    check = PolicyCheck(
        policy_id=policy_id,
        agent_id=data.agent_id,
        action_type=data.action_type,
        context=data.context,
        result=result,
    )
    db.add(check)
    db.commit()
    db.refresh(check)
    return check


@router.get("/checks/recent", response_model=list[PolicyCheckResponse])
def list_recent_checks(limit: int = 50, db: Session = Depends(get_db)):
    return db.query(PolicyCheck).order_by(PolicyCheck.checked_at.desc()).limit(limit).all()


# --- Permissions ---

@router.get("/permissions/list", response_model=list[PermissionResponse])
def list_permissions(db: Session = Depends(get_db)):
    return db.query(Permission).all()


@router.post("/permissions/create", response_model=PermissionResponse, status_code=201)
def create_permission(data: PermissionCreate, db: Session = Depends(get_db)):
    perm = Permission(**data.model_dump())
    db.add(perm)
    db.commit()
    db.refresh(perm)
    return perm


# --- Agent Permissions ---

@router.get("/agent-permissions/list", response_model=list[AgentPermissionResponse])
def list_agent_permissions(agent_id: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(AgentPermission)
    if agent_id:
        q = q.filter(AgentPermission.agent_id == agent_id)
    return q.all()


@router.post("/agent-permissions/grant", response_model=AgentPermissionResponse, status_code=201)
def grant_agent_permission(data: AgentPermissionCreate, db: Session = Depends(get_db)):
    perm = db.query(Permission).filter(Permission.id == data.permission_id).first()
    if not perm:
        raise HTTPException(status_code=404, detail="Permission not found")
    agent_perm = AgentPermission(**data.model_dump())
    db.add(agent_perm)
    db.commit()
    db.refresh(agent_perm)
    return agent_perm


@router.patch("/agent-permissions/{ap_id}/revoke", response_model=AgentPermissionResponse)
def revoke_agent_permission(ap_id: str, db: Session = Depends(get_db)):
    ap = db.query(AgentPermission).filter(AgentPermission.id == ap_id).first()
    if not ap:
        raise HTTPException(status_code=404, detail="Agent permission not found")
    ap.is_active = False
    db.commit()
    db.refresh(ap)
    return ap


# --- Approval Policies ---

@router.get("/approvals/list", response_model=list[ApprovalPolicyResponse])
def list_approval_policies(db: Session = Depends(get_db)):
    return db.query(ApprovalPolicy).all()


@router.post("/approvals/create", response_model=ApprovalPolicyResponse, status_code=201)
def create_approval_policy(data: ApprovalPolicyCreate, db: Session = Depends(get_db)):
    policy = ApprovalPolicy(**data.model_dump())
    db.add(policy)
    db.commit()
    db.refresh(policy)
    return policy


@router.patch("/approvals/{approval_id}/toggle", response_model=ApprovalPolicyResponse)
def toggle_approval_policy(approval_id: str, db: Session = Depends(get_db)):
    policy = db.query(ApprovalPolicy).filter(ApprovalPolicy.id == approval_id).first()
    if not policy:
        raise HTTPException(status_code=404, detail="Approval policy not found")
    policy.is_active = not policy.is_active
    db.commit()
    db.refresh(policy)
    return policy


# --- Sensitive Actions ---

@router.get("/sensitive-actions/list", response_model=list[SensitiveActionResponse])
def list_sensitive_actions(db: Session = Depends(get_db)):
    return db.query(SensitiveAction).order_by(SensitiveAction.created_at.desc()).all()


@router.post("/sensitive-actions/register", response_model=SensitiveActionResponse, status_code=201)
def register_sensitive_action(data: SensitiveActionCreate, db: Session = Depends(get_db)):
    if data.policy_id:
        policy = db.query(GlobalPolicy).filter(GlobalPolicy.id == data.policy_id).first()
        if not policy:
            raise HTTPException(status_code=404, detail="Policy not found")
    action = SensitiveAction(**data.model_dump())
    db.add(action)
    db.commit()
    db.refresh(action)
    return action
