from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.hiring.models import (
    AgentCandidate, AgentFactoryRun, AgentSuspension, BottleneckReport,
    CapacityReport, DepartmentProposal, FactoryRunStatus, FireRequest,
    HireRequest, HiringStatus, SuspensionStatus,
)
from app.hiring.schemas import (
    AgentCandidateCreate, AgentCandidateResponse,
    AgentFactoryRunCreate, AgentFactoryRunResponse,
    AgentSuspensionCreate, AgentSuspensionResponse,
    BottleneckReportCreate, BottleneckReportResponse,
    CapacityReportCreate, CapacityReportResponse,
    DepartmentProposalCreate, DepartmentProposalResponse,
    FireRequestCreate, FireRequestResponse,
    HireRequestCreate, HireRequestResponse,
)

router = APIRouter(prefix="/api/hiring", tags=["hiring"])


# --- Candidates ---

@router.get("/candidates", response_model=list[AgentCandidateResponse])
def list_candidates(db: Session = Depends(get_db)):
    return db.query(AgentCandidate).order_by(AgentCandidate.created_at.desc()).all()


@router.post("/candidates", response_model=AgentCandidateResponse, status_code=201)
def create_candidate(data: AgentCandidateCreate, db: Session = Depends(get_db)):
    candidate = AgentCandidate(**data.model_dump())
    db.add(candidate)
    db.commit()
    db.refresh(candidate)
    return candidate


# --- Hire Requests ---

@router.get("/hire-requests", response_model=list[HireRequestResponse])
def list_hire_requests(db: Session = Depends(get_db)):
    return db.query(HireRequest).order_by(HireRequest.created_at.desc()).all()


@router.post("/hire-requests", response_model=HireRequestResponse, status_code=201)
def create_hire_request(data: HireRequestCreate, db: Session = Depends(get_db)):
    request = HireRequest(**data.model_dump())
    db.add(request)
    db.commit()
    db.refresh(request)
    return request


@router.patch("/hire-requests/{request_id}/status", response_model=HireRequestResponse)
def update_hire_status(request_id: str, status: HiringStatus, db: Session = Depends(get_db)):
    req = db.query(HireRequest).filter(HireRequest.id == request_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")
    req.status = status
    req.processed_at = datetime.utcnow()
    db.commit()
    db.refresh(req)
    return req


# --- Fire Requests ---

@router.get("/fire-requests", response_model=list[FireRequestResponse])
def list_fire_requests(db: Session = Depends(get_db)):
    return db.query(FireRequest).order_by(FireRequest.created_at.desc()).all()


@router.post("/fire-requests", response_model=FireRequestResponse, status_code=201)
def create_fire_request(data: FireRequestCreate, db: Session = Depends(get_db)):
    req = FireRequest(**data.model_dump())
    db.add(req)
    db.commit()
    db.refresh(req)
    return req


@router.patch("/fire-requests/{request_id}/status", response_model=FireRequestResponse)
def update_fire_status(request_id: str, status: HiringStatus, db: Session = Depends(get_db)):
    req = db.query(FireRequest).filter(FireRequest.id == request_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Fire request not found")
    req.status = status
    req.processed_at = datetime.utcnow()
    db.commit()
    db.refresh(req)
    return req


# --- Agent Suspensions ---

@router.get("/suspensions", response_model=list[AgentSuspensionResponse])
def list_suspensions(db: Session = Depends(get_db)):
    return db.query(AgentSuspension).order_by(AgentSuspension.created_at.desc()).all()


@router.post("/suspensions", response_model=AgentSuspensionResponse, status_code=201)
def create_suspension(data: AgentSuspensionCreate, db: Session = Depends(get_db)):
    suspension = AgentSuspension(**data.model_dump())
    db.add(suspension)
    db.commit()
    db.refresh(suspension)
    return suspension


@router.patch("/suspensions/{suspension_id}/lift", response_model=AgentSuspensionResponse)
def lift_suspension(suspension_id: str, db: Session = Depends(get_db)):
    suspension = db.query(AgentSuspension).filter(AgentSuspension.id == suspension_id).first()
    if not suspension:
        raise HTTPException(status_code=404, detail="Suspension not found")
    suspension.status = SuspensionStatus.lifted
    suspension.lifted_at = datetime.utcnow()
    db.commit()
    db.refresh(suspension)
    return suspension


# --- Department Proposals ---

@router.get("/department-proposals", response_model=list[DepartmentProposalResponse])
def list_department_proposals(db: Session = Depends(get_db)):
    return db.query(DepartmentProposal).order_by(DepartmentProposal.created_at.desc()).all()


@router.post("/department-proposals", response_model=DepartmentProposalResponse, status_code=201)
def create_department_proposal(data: DepartmentProposalCreate, db: Session = Depends(get_db)):
    proposal = DepartmentProposal(**data.model_dump())
    db.add(proposal)
    db.commit()
    db.refresh(proposal)
    return proposal


@router.patch("/department-proposals/{proposal_id}/decide", response_model=DepartmentProposalResponse)
def decide_department_proposal(proposal_id: str, status: HiringStatus, db: Session = Depends(get_db)):
    proposal = db.query(DepartmentProposal).filter(DepartmentProposal.id == proposal_id).first()
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    proposal.status = status
    proposal.decided_at = datetime.utcnow()
    db.commit()
    db.refresh(proposal)
    return proposal


# --- Capacity Reports ---

@router.get("/capacity-reports", response_model=list[CapacityReportResponse])
def list_capacity_reports(db: Session = Depends(get_db)):
    return db.query(CapacityReport).order_by(CapacityReport.generated_at.desc()).all()


@router.post("/capacity-reports", response_model=CapacityReportResponse, status_code=201)
def create_capacity_report(data: CapacityReportCreate, db: Session = Depends(get_db)):
    report = CapacityReport(**data.model_dump())
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


# --- Bottleneck Reports ---

@router.get("/bottleneck-reports", response_model=list[BottleneckReportResponse])
def list_bottleneck_reports(db: Session = Depends(get_db)):
    return db.query(BottleneckReport).order_by(BottleneckReport.created_at.desc()).all()


@router.post("/bottleneck-reports", response_model=BottleneckReportResponse, status_code=201)
def create_bottleneck_report(data: BottleneckReportCreate, db: Session = Depends(get_db)):
    report = BottleneckReport(**data.model_dump())
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


# --- Agent Factory Runs ---

@router.get("/factory-runs", response_model=list[AgentFactoryRunResponse])
def list_factory_runs(db: Session = Depends(get_db)):
    return db.query(AgentFactoryRun).order_by(AgentFactoryRun.created_at.desc()).all()


@router.post("/factory-runs", response_model=AgentFactoryRunResponse, status_code=201)
def create_factory_run(data: AgentFactoryRunCreate, db: Session = Depends(get_db)):
    run = AgentFactoryRun(**data.model_dump())
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


@router.post("/factory-runs/{run_id}/start", response_model=AgentFactoryRunResponse)
def start_factory_run(run_id: str, db: Session = Depends(get_db)):
    run = db.query(AgentFactoryRun).filter(AgentFactoryRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Factory run not found")
    run.status = FactoryRunStatus.running
    run.started_at = datetime.utcnow()
    db.commit()
    db.refresh(run)
    return run


@router.post("/factory-runs/{run_id}/complete", response_model=AgentFactoryRunResponse)
def complete_factory_run(run_id: str, agents_created: int = 1, db: Session = Depends(get_db)):
    run = db.query(AgentFactoryRun).filter(AgentFactoryRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Factory run not found")
    run.status = FactoryRunStatus.completed
    run.agents_created = agents_created
    run.finished_at = datetime.utcnow()
    db.commit()
    db.refresh(run)
    return run
