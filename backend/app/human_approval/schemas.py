from datetime import datetime
from typing import Optional
from pydantic import BaseModel
from app.human_approval.models import QuestionStatus, ApprovalStatus, RiskLevel, InterruptType, InterruptStatus


class HumanQuestionCreate(BaseModel):
    workflow_run_id: Optional[str] = None
    agent_run_id: Optional[str] = None
    question: str
    context: str = ""


class HumanQuestionAnswer(BaseModel):
    answer: str


class HumanQuestionResponse(BaseModel):
    id: str
    workflow_run_id: Optional[str]
    agent_run_id: Optional[str]
    question: str
    context: str
    status: QuestionStatus
    answer: Optional[str]
    asked_at: datetime
    answered_at: Optional[datetime]

    model_config = {"from_attributes": True}


class ApprovalRequestCreate(BaseModel):
    workflow_run_id: Optional[str] = None
    agent_run_id: Optional[str] = None
    action_type: str
    description: str = ""
    risk_level: RiskLevel = RiskLevel.low
    requested_by: str = "system"


class ApprovalDecision(BaseModel):
    reason: str = ""


class ApprovalRequestResponse(BaseModel):
    id: str
    workflow_run_id: Optional[str]
    agent_run_id: Optional[str]
    action_type: str
    description: str
    risk_level: RiskLevel
    status: ApprovalStatus
    requested_by: str
    decision_reason: str
    created_at: datetime
    decided_at: Optional[datetime]

    model_config = {"from_attributes": True}


class WorkflowInterruptCreate(BaseModel):
    workflow_run_id: str
    interrupt_type: InterruptType
    reference_id: str


class WorkflowInterruptResponse(BaseModel):
    id: str
    workflow_run_id: str
    interrupt_type: InterruptType
    reference_id: str
    status: InterruptStatus
    created_at: datetime
    resolved_at: Optional[datetime]

    model_config = {"from_attributes": True}
