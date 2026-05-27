from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.itil.models import (
    ChangeRequest, ChangeRequestStatus, Incident, IncidentComment, IncidentEvidence, IncidentStatus,
    OperationalEvent, Postmortem, Problem, ProblemStatus, Runbook, RunbookStep,
    ServiceRequest, ServiceRequestStatus, SLAPolicy,
)
from app.itil.schemas import (
    ChangeRequestCreate, ChangeRequestResponse, ChangeRequestUpdate,
    IncidentCommentCreate, IncidentCommentResponse,
    IncidentCreate, IncidentEvidenceCreate, IncidentEvidenceResponse, IncidentResponse, IncidentUpdate,
    ITILDashboard, OperationalEventCreate, OperationalEventResponse,
    PostmortemCreate, PostmortemResponse,
    ProblemCreate, ProblemResponse, ProblemUpdate,
    RunbookCreate, RunbookResponse, RunbookStepCreate, RunbookStepResponse,
    ServiceRequestCreate, ServiceRequestResponse,
    SLAPolicyCreate, SLAPolicyResponse,
)
from app.pipeline.models import PipelineTask, TaskStatus

router = APIRouter(prefix="/api/itil", tags=["itil"])


def _sync_ticket_status(db: Session, incident_id: str, new_status: TaskStatus):
    task = db.query(PipelineTask).filter(PipelineTask.itil_incident_id == incident_id).first()
    if task:
        task.status = new_status
        if new_status == TaskStatus.completed:
            from datetime import datetime
            task.completed_at = datetime.utcnow()


# Incidents
@router.get("/incidents", response_model=list[IncidentResponse])
def list_incidents(status: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(Incident)
    if status:
        q = q.filter(Incident.status == status)
    return q.order_by(Incident.created_at.desc()).all()


@router.post("/incidents", response_model=IncidentResponse, status_code=201)
def create_incident(data: IncidentCreate, db: Session = Depends(get_db)):
    incident = Incident(**data.model_dump())
    db.add(incident)
    db.flush()

    task = PipelineTask(
        title=f"[ITIL] {incident.title}",
        description=incident.description,
        task_type="itil_fix",
        task_origin="itil",
        itil_incident_id=incident.id,
        status=TaskStatus.unassigned,
        priority=incident.priority.value if incident.priority else None,
        severity=incident.severity.value if incident.severity else None,
        source=incident.source or "ITIL",
        requester_name=incident.requester_name,
    )
    db.add(task)

    db.add(IncidentComment(
        incident_id=incident.id,
        author_name="Sistema",
        author_type="system",
        content="📋 Ticket unificado criado no Task Board.",
    ))
    db.commit()
    db.refresh(incident)
    return incident


@router.get("/incidents/{incident_id}", response_model=IncidentResponse)
def get_incident(incident_id: str, db: Session = Depends(get_db)):
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")
    return incident


@router.patch("/incidents/{incident_id}", response_model=IncidentResponse)
def update_incident(incident_id: str, data: IncidentUpdate, db: Session = Depends(get_db)):
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(incident, field, value)
    db.commit()
    db.refresh(incident)
    return incident


@router.post("/incidents/{incident_id}/resolve", response_model=IncidentResponse)
def resolve_incident(incident_id: str, db: Session = Depends(get_db)):
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")
    incident.status = IncidentStatus.resolved
    incident.resolved_at = datetime.utcnow()
    db.add(IncidentComment(
        incident_id=incident.id,
        author_name="Sistema",
        author_type="system",
        content="✅ Chamado encerrado manualmente.",
    ))
    _sync_ticket_status(db, incident_id, TaskStatus.completed)
    task = db.query(PipelineTask).filter(PipelineTask.itil_incident_id == incident_id).first()
    if task:
        evidence = (task.evidence_log or []) + [{
            "step": "completed",
            "author": "Sistema",
            "author_type": "system",
            "content": "Incidente resolvido via ITIL.",
            "timestamp": datetime.utcnow().isoformat(),
        }]
        task.evidence_log = evidence
    db.commit()
    db.refresh(incident)
    return incident


@router.get("/incidents/{incident_id}/comments", response_model=list[IncidentCommentResponse])
def list_comments(incident_id: str, db: Session = Depends(get_db)):
    return db.query(IncidentComment).filter(IncidentComment.incident_id == incident_id).order_by(IncidentComment.created_at).all()


@router.post("/incidents/{incident_id}/comments", response_model=IncidentCommentResponse, status_code=201)
def add_comment(incident_id: str, data: IncidentCommentCreate, db: Session = Depends(get_db)):
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")
    comment = IncidentComment(incident_id=incident_id, **data.model_dump())
    db.add(comment)
    if incident.status == IncidentStatus.open:
        try:
            incident.status = IncidentStatus.in_progress
        except Exception:
            pass
    task = db.query(PipelineTask).filter(PipelineTask.itil_incident_id == incident_id).first()
    if task and task.status == TaskStatus.assigned:
        task.status = TaskStatus.analyzing
        evidence = (task.evidence_log or []) + [{
            "step": "analyzing",
            "author": data.author_name,
            "author_type": data.author_type,
            "content": data.content,
            "timestamp": datetime.utcnow().isoformat(),
        }]
        task.evidence_log = evidence
    db.commit()
    db.refresh(comment)
    return comment


@router.get("/incidents/{incident_id}/evidence", response_model=list[IncidentEvidenceResponse])
def list_evidence(incident_id: str, db: Session = Depends(get_db)):
    return db.query(IncidentEvidence).filter(IncidentEvidence.incident_id == incident_id).order_by(IncidentEvidence.created_at).all()


@router.post("/incidents/{incident_id}/evidence", response_model=IncidentEvidenceResponse, status_code=201)
def add_evidence(incident_id: str, data: IncidentEvidenceCreate, db: Session = Depends(get_db)):
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")
    ev = IncidentEvidence(incident_id=incident_id, **data.model_dump())
    db.add(ev)
    db.commit()
    db.refresh(ev)
    return ev


@router.post("/incidents/{incident_id}/assign", response_model=IncidentResponse)
def assign_incident(incident_id: str, data: IncidentUpdate, db: Session = Depends(get_db)):
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(incident, field, value)
    # Resolve department/team/agent names for the comment
    parts = []
    if data.assigned_department_id:
        from app.organization.models import Department
        dept = db.get(Department, data.assigned_department_id)
        if dept:
            parts.append(f"departamento **{dept.name}**")
    if data.assigned_team_id:
        from app.organization.models import Team
        team = db.get(Team, data.assigned_team_id)
        if team:
            parts.append(f"time **{team.name}**")
    if data.assigned_agent_id:
        from app.organization.models import Agent
        agent = db.get(Agent, data.assigned_agent_id)
        if agent:
            parts.append(f"agente **{agent.name}**")
    if parts:
        db.add(IncidentComment(
            incident_id=incident.id,
            author_name="Sistema",
            author_type="system",
            content=f"Atribuido a: {', '.join(parts)}.",
        ))
    task = db.query(PipelineTask).filter(PipelineTask.itil_incident_id == incident_id).first()
    if task:
        task.status = TaskStatus.assigned
        evidence = (task.evidence_log or []) + [{
            "step": "assigned",
            "content": f"Chamado atribuido via ITIL. {', '.join(parts) if parts else 'Atualizado'}",
            "timestamp": datetime.utcnow().isoformat(),
        }]
        task.evidence_log = evidence
    db.commit()
    db.refresh(incident)
    return incident


# Change Requests
@router.get("/change-requests", response_model=list[ChangeRequestResponse])
def list_change_requests(db: Session = Depends(get_db)):
    return db.query(ChangeRequest).order_by(ChangeRequest.created_at.desc()).all()


@router.post("/change-requests", response_model=ChangeRequestResponse, status_code=201)
def create_change_request(data: ChangeRequestCreate, db: Session = Depends(get_db)):
    cr = ChangeRequest(**data.model_dump())
    db.add(cr)
    db.commit()
    db.refresh(cr)
    return cr


@router.get("/change-requests/{cr_id}", response_model=ChangeRequestResponse)
def get_change_request(cr_id: str, db: Session = Depends(get_db)):
    cr = db.query(ChangeRequest).filter(ChangeRequest.id == cr_id).first()
    if not cr:
        raise HTTPException(status_code=404, detail="Change request not found")
    return cr


@router.patch("/change-requests/{cr_id}", response_model=ChangeRequestResponse)
def update_change_request(cr_id: str, data: ChangeRequestUpdate, db: Session = Depends(get_db)):
    cr = db.query(ChangeRequest).filter(ChangeRequest.id == cr_id).first()
    if not cr:
        raise HTTPException(status_code=404, detail="Change request not found")
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(cr, field, value)
    db.commit()
    db.refresh(cr)
    return cr


@router.post("/change-requests/{cr_id}/approve", response_model=ChangeRequestResponse)
def approve_change_request(cr_id: str, db: Session = Depends(get_db)):
    cr = db.query(ChangeRequest).filter(ChangeRequest.id == cr_id).first()
    if not cr:
        raise HTTPException(status_code=404, detail="Change request not found")
    cr.status = ChangeRequestStatus.approved
    db.commit()
    db.refresh(cr)
    return cr


@router.post("/change-requests/{cr_id}/implement", response_model=ChangeRequestResponse)
def implement_change_request(cr_id: str, db: Session = Depends(get_db)):
    cr = db.query(ChangeRequest).filter(ChangeRequest.id == cr_id).first()
    if not cr:
        raise HTTPException(status_code=404, detail="Change request not found")
    cr.status = ChangeRequestStatus.implemented
    cr.implemented_at = datetime.utcnow()
    db.commit()
    db.refresh(cr)
    return cr


# Service Requests
@router.get("/service-requests", response_model=list[ServiceRequestResponse])
def list_service_requests(db: Session = Depends(get_db)):
    return db.query(ServiceRequest).order_by(ServiceRequest.created_at.desc()).all()


@router.post("/service-requests", response_model=ServiceRequestResponse, status_code=201)
def create_service_request(data: ServiceRequestCreate, db: Session = Depends(get_db)):
    sr = ServiceRequest(**data.model_dump())
    db.add(sr)
    db.commit()
    db.refresh(sr)
    return sr


@router.post("/service-requests/{sr_id}/close", response_model=ServiceRequestResponse)
def close_service_request(sr_id: str, db: Session = Depends(get_db)):
    sr = db.query(ServiceRequest).filter(ServiceRequest.id == sr_id).first()
    if not sr:
        raise HTTPException(status_code=404, detail="Service request not found")
    sr.status = ServiceRequestStatus.closed
    db.commit()
    db.refresh(sr)
    return sr


# Runbooks
@router.get("/runbooks", response_model=list[RunbookResponse])
def list_runbooks(db: Session = Depends(get_db)):
    return db.query(Runbook).order_by(Runbook.created_at.desc()).all()


@router.post("/runbooks", response_model=RunbookResponse, status_code=201)
def create_runbook(data: RunbookCreate, db: Session = Depends(get_db)):
    rb = Runbook(**data.model_dump())
    db.add(rb)
    db.commit()
    db.refresh(rb)
    return rb


@router.get("/runbooks/{runbook_id}", response_model=RunbookResponse)
def get_runbook(runbook_id: str, db: Session = Depends(get_db)):
    rb = db.query(Runbook).filter(Runbook.id == runbook_id).first()
    if not rb:
        raise HTTPException(status_code=404, detail="Runbook not found")
    return rb


@router.post("/runbooks/{runbook_id}/steps", response_model=RunbookStepResponse, status_code=201)
def add_runbook_step(runbook_id: str, data: RunbookStepCreate, db: Session = Depends(get_db)):
    rb = db.query(Runbook).filter(Runbook.id == runbook_id).first()
    if not rb:
        raise HTTPException(status_code=404, detail="Runbook not found")
    step = RunbookStep(runbook_id=runbook_id, **data.model_dump())
    db.add(step)
    db.commit()
    db.refresh(step)
    return step


# Postmortems
@router.get("/postmortems", response_model=list[PostmortemResponse])
def list_postmortems(db: Session = Depends(get_db)):
    return db.query(Postmortem).order_by(Postmortem.created_at.desc()).all()


@router.post("/postmortems", response_model=PostmortemResponse, status_code=201)
def create_postmortem(data: PostmortemCreate, db: Session = Depends(get_db)):
    pm = Postmortem(**data.model_dump())
    db.add(pm)
    db.commit()
    db.refresh(pm)
    return pm


# Operational Events
@router.get("/operational-events", response_model=list[OperationalEventResponse])
def list_operational_events(db: Session = Depends(get_db)):
    return db.query(OperationalEvent).order_by(OperationalEvent.created_at.desc()).all()


@router.post("/operational-events", response_model=OperationalEventResponse, status_code=201)
def create_operational_event(data: OperationalEventCreate, db: Session = Depends(get_db)):
    event = OperationalEvent(**data.model_dump())
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


# Problems
@router.get("/problems", response_model=list[ProblemResponse])
def list_problems(status: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(Problem)
    if status:
        q = q.filter(Problem.status == status)
    return q.order_by(Problem.created_at.desc()).all()


@router.post("/problems", response_model=ProblemResponse, status_code=201)
def create_problem(data: ProblemCreate, db: Session = Depends(get_db)):
    problem = Problem(**data.model_dump())
    db.add(problem)
    db.commit()
    db.refresh(problem)
    return problem


@router.get("/problems/{problem_id}", response_model=ProblemResponse)
def get_problem(problem_id: str, db: Session = Depends(get_db)):
    problem = db.query(Problem).filter(Problem.id == problem_id).first()
    if not problem:
        raise HTTPException(status_code=404, detail="Problem not found")
    return problem


@router.patch("/problems/{problem_id}", response_model=ProblemResponse)
def update_problem(problem_id: str, data: ProblemUpdate, db: Session = Depends(get_db)):
    problem = db.query(Problem).filter(Problem.id == problem_id).first()
    if not problem:
        raise HTTPException(status_code=404, detail="Problem not found")
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(problem, field, value)
    db.commit()
    db.refresh(problem)
    return problem


@router.post("/problems/{problem_id}/resolve", response_model=ProblemResponse)
def resolve_problem(problem_id: str, db: Session = Depends(get_db)):
    problem = db.query(Problem).filter(Problem.id == problem_id).first()
    if not problem:
        raise HTTPException(status_code=404, detail="Problem not found")
    problem.status = ProblemStatus.resolved
    problem.resolved_at = datetime.utcnow()
    db.commit()
    db.refresh(problem)
    return problem


# SLA Policies
@router.get("/sla-policies", response_model=list[SLAPolicyResponse])
def list_sla_policies(db: Session = Depends(get_db)):
    return db.query(SLAPolicy).order_by(SLAPolicy.created_at.desc()).all()


@router.post("/sla-policies", response_model=SLAPolicyResponse, status_code=201)
def create_sla_policy(data: SLAPolicyCreate, db: Session = Depends(get_db)):
    policy = SLAPolicy(**data.model_dump())
    db.add(policy)
    db.commit()
    db.refresh(policy)
    return policy


@router.patch("/sla-policies/{policy_id}/toggle", response_model=SLAPolicyResponse)
def toggle_sla_policy(policy_id: str, db: Session = Depends(get_db)):
    policy = db.query(SLAPolicy).filter(SLAPolicy.id == policy_id).first()
    if not policy:
        raise HTTPException(status_code=404, detail="SLA policy not found")
    policy.is_active = not policy.is_active
    db.commit()
    db.refresh(policy)
    return policy


# Dashboard
@router.get("/dashboard", response_model=ITILDashboard)
def itil_dashboard(db: Session = Depends(get_db)):
    return ITILDashboard(
        incidents_open=db.query(Incident).filter(Incident.status == IncidentStatus.open).count(),
        changes_pending=db.query(ChangeRequest).filter(ChangeRequest.status == ChangeRequestStatus.pending_approval).count(),
        service_requests_open=db.query(ServiceRequest).filter(ServiceRequest.status == ServiceRequestStatus.open).count(),
        runbooks_active=db.query(Runbook).filter(Runbook.is_active == True).count(),
        problems_open=db.query(Problem).filter(Problem.status == ProblemStatus.open).count(),
        sla_policies_active=db.query(SLAPolicy).filter(SLAPolicy.is_active == True).count(),
    )
