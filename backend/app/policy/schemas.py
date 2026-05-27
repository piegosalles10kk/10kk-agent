from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict


# --- Global Policies ---

class GlobalPolicyCreate(BaseModel):
    name: str
    description: Optional[str] = None
    scope: str = "system"
    rule_definition: Dict[str, Any] = {}
    is_active: bool = True


class GlobalPolicyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: Optional[str]
    scope: str
    rule_definition: Dict[str, Any]
    is_active: bool
    created_at: datetime
    updated_at: datetime


# --- Policy Rules ---

class PolicyRuleCreate(BaseModel):
    condition: Dict[str, Any] = {}
    action: str = "deny"  # allow, deny, require_approval
    priority: int = 0


class PolicyRuleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    policy_id: str
    condition: Dict[str, Any]
    action: str
    priority: int
    created_at: datetime


# --- Policy Checks ---

class PolicyCheckCreate(BaseModel):
    agent_id: Optional[str] = None
    action_type: str
    context: Dict[str, Any] = {}


class PolicyCheckResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    policy_id: Optional[str]
    agent_id: Optional[str]
    action_type: str
    context: Dict[str, Any]
    result: str
    checked_at: datetime


# --- Permissions ---

class PermissionCreate(BaseModel):
    name: str
    description: Optional[str] = None
    resource_type: str
    action: str


class PermissionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: Optional[str]
    resource_type: str
    action: str
    created_at: datetime


# --- Agent Permissions ---

class AgentPermissionCreate(BaseModel):
    agent_id: str
    permission_id: str
    granted_by: Optional[str] = None


class AgentPermissionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    agent_id: str
    permission_id: str
    granted_by: Optional[str]
    is_active: bool
    created_at: datetime


# --- Approval Policies ---

class ApprovalPolicyCreate(BaseModel):
    name: str
    description: Optional[str] = None
    trigger_condition: Dict[str, Any] = {}
    approvers: List[str] = []
    min_approvals: int = 1


class ApprovalPolicyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: Optional[str]
    trigger_condition: Dict[str, Any]
    approvers: List[str]
    min_approvals: int
    is_active: bool
    created_at: datetime


# --- Sensitive Actions ---

class SensitiveActionCreate(BaseModel):
    action_type: str
    description: Optional[str] = None
    requires_approval: bool = True
    risk_level: str = "medium"
    policy_id: Optional[str] = None


class SensitiveActionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    action_type: str
    description: Optional[str]
    requires_approval: bool
    risk_level: str
    policy_id: Optional[str]
    created_at: datetime
