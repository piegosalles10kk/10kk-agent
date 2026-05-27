from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.human_approval.models import ApprovalRequest, ApprovalStatus, HumanQuestion, InterruptStatus, QuestionStatus, WorkflowInterrupt
from app.human_approval.schemas import (
    ApprovalDecision,
    ApprovalRequestCreate,
    ApprovalRequestResponse,
    HumanQuestionAnswer,
    HumanQuestionCreate,
    HumanQuestionResponse,
    WorkflowInterruptCreate,
    WorkflowInterruptResponse,
)

router = APIRouter(prefix="/api", tags=["human-approval"])


@router.post("/human-questions", response_model=HumanQuestionResponse, status_code=201)
def create_human_question(data: HumanQuestionCreate, db: Session = Depends(get_db)):
    q = HumanQuestion(**data.model_dump())
    db.add(q)
    db.commit()
    db.refresh(q)
    return q


@router.get("/human-questions", response_model=list[HumanQuestionResponse])
def list_human_questions(db: Session = Depends(get_db)):
    return db.query(HumanQuestion).order_by(HumanQuestion.asked_at.desc()).all()


@router.get("/human-questions/{question_id}", response_model=HumanQuestionResponse)
def get_human_question(question_id: str, db: Session = Depends(get_db)):
    q = db.query(HumanQuestion).filter(HumanQuestion.id == question_id).first()
    if not q:
        raise HTTPException(status_code=404, detail="Question not found")
    return q


@router.post("/human-questions/{question_id}/answer", response_model=HumanQuestionResponse)
def answer_human_question(question_id: str, data: HumanQuestionAnswer, db: Session = Depends(get_db)):
    q = db.query(HumanQuestion).filter(HumanQuestion.id == question_id).first()
    if not q:
        raise HTTPException(status_code=404, detail="Question not found")
    q.answer = data.answer
    q.status = QuestionStatus.answered
    q.answered_at = datetime.utcnow()
    db.commit()
    db.refresh(q)
    return q


@router.post("/approval-requests", response_model=ApprovalRequestResponse, status_code=201)
def create_approval_request(data: ApprovalRequestCreate, db: Session = Depends(get_db)):
    req = ApprovalRequest(**data.model_dump())
    db.add(req)
    db.commit()
    db.refresh(req)
    return req


@router.get("/approval-requests", response_model=list[ApprovalRequestResponse])
def list_approval_requests(status: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(ApprovalRequest)
    if status:
        q = q.filter(ApprovalRequest.status == status)
    return q.order_by(ApprovalRequest.created_at.desc()).all()


@router.get("/approval-requests/{request_id}", response_model=ApprovalRequestResponse)
def get_approval_request(request_id: str, db: Session = Depends(get_db)):
    req = db.query(ApprovalRequest).filter(ApprovalRequest.id == request_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Approval request not found")
    return req


@router.post("/approval-requests/{request_id}/approve", response_model=ApprovalRequestResponse)
def approve_request(request_id: str, data: ApprovalDecision, db: Session = Depends(get_db)):
    req = db.query(ApprovalRequest).filter(ApprovalRequest.id == request_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Approval request not found")
    req.status = ApprovalStatus.approved
    req.decision_reason = data.reason
    req.decided_at = datetime.utcnow()
    db.commit()
    db.refresh(req)
    return req


@router.post("/approval-requests/{request_id}/reject", response_model=ApprovalRequestResponse)
def reject_request(request_id: str, data: ApprovalDecision, db: Session = Depends(get_db)):
    req = db.query(ApprovalRequest).filter(ApprovalRequest.id == request_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Approval request not found")
    req.status = ApprovalStatus.rejected
    req.decision_reason = data.reason
    req.decided_at = datetime.utcnow()
    db.commit()
    db.refresh(req)
    return req


@router.post("/workflow-interrupts", response_model=WorkflowInterruptResponse, status_code=201)
def create_workflow_interrupt(data: WorkflowInterruptCreate, db: Session = Depends(get_db)):
    interrupt = WorkflowInterrupt(**data.model_dump())
    db.add(interrupt)
    db.commit()
    db.refresh(interrupt)
    return interrupt


@router.get("/workflow-interrupts", response_model=list[WorkflowInterruptResponse])
def list_workflow_interrupts(status: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(WorkflowInterrupt)
    if status:
        q = q.filter(WorkflowInterrupt.status == status)
    return q.order_by(WorkflowInterrupt.created_at.desc()).all()


@router.post("/workflow-interrupts/{interrupt_id}/resolve", response_model=WorkflowInterruptResponse)
def resolve_interrupt(interrupt_id: str, db: Session = Depends(get_db)):
    interrupt = db.query(WorkflowInterrupt).filter(WorkflowInterrupt.id == interrupt_id).first()
    if not interrupt:
        raise HTTPException(status_code=404, detail="Interrupt not found")
    interrupt.status = InterruptStatus.resolved
    interrupt.resolved_at = datetime.utcnow()
    db.commit()
    db.refresh(interrupt)
    return interrupt
