from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.scheduler.models import (
    AgentRoutine, CronTrigger, JobExecution, JobRetryPolicy,
    JobStatus, ExecutionStatus, RecurringWorkflow, ScheduledJob,
)
from app.scheduler.schemas import (
    AgentRoutineCreate, AgentRoutineResponse,
    CronTriggerCreate, CronTriggerResponse,
    JobExecutionResponse, JobRetryPolicyCreate, JobRetryPolicyResponse,
    RecurringWorkflowCreate, RecurringWorkflowResponse,
    ScheduledJobCreate, ScheduledJobResponse,
    SchedulerDashboard,
)

router = APIRouter(prefix="/api/scheduler", tags=["scheduler"])


# Scheduled Jobs
@router.get("/jobs", response_model=list[ScheduledJobResponse])
def list_jobs(db: Session = Depends(get_db)):
    return db.query(ScheduledJob).order_by(ScheduledJob.created_at.desc()).all()


@router.post("/jobs", response_model=ScheduledJobResponse, status_code=201)
def create_job(data: ScheduledJobCreate, db: Session = Depends(get_db)):
    job = ScheduledJob(**data.model_dump())
    if job.interval_seconds and not job.next_run_at:
        job.next_run_at = datetime.utcnow() + timedelta(seconds=job.interval_seconds)
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


@router.get("/jobs/{job_id}", response_model=ScheduledJobResponse)
def get_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(ScheduledJob).filter(ScheduledJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.patch("/jobs/{job_id}/pause", response_model=ScheduledJobResponse)
def pause_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(ScheduledJob).filter(ScheduledJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    job.status = JobStatus.paused
    db.commit()
    db.refresh(job)
    return job


@router.patch("/jobs/{job_id}/resume", response_model=ScheduledJobResponse)
def resume_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(ScheduledJob).filter(ScheduledJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    job.status = JobStatus.active
    db.commit()
    db.refresh(job)
    return job


@router.post("/jobs/{job_id}/trigger", response_model=JobExecutionResponse)
def trigger_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(ScheduledJob).filter(ScheduledJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    execution = JobExecution(job_id=job.id, status=ExecutionStatus.running, started_at=datetime.utcnow())
    db.add(execution)
    job.last_run_at = datetime.utcnow()
    db.commit()
    db.refresh(execution)
    return execution


# Retry Policies
@router.post("/jobs/{job_id}/retry-policy", response_model=JobRetryPolicyResponse, status_code=201)
def create_retry_policy(job_id: str, data: JobRetryPolicyCreate, db: Session = Depends(get_db)):
    job = db.query(ScheduledJob).filter(ScheduledJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    existing = db.query(JobRetryPolicy).filter(JobRetryPolicy.job_id == job_id).first()
    if existing:
        raise HTTPException(status_code=400, detail="Retry policy already exists for this job")
    policy = JobRetryPolicy(job_id=job_id, **data.model_dump())
    db.add(policy)
    db.commit()
    db.refresh(policy)
    return policy


@router.get("/jobs/{job_id}/retry-policy", response_model=JobRetryPolicyResponse)
def get_retry_policy(job_id: str, db: Session = Depends(get_db)):
    policy = db.query(JobRetryPolicy).filter(JobRetryPolicy.job_id == job_id).first()
    if not policy:
        raise HTTPException(status_code=404, detail="Retry policy not found")
    return policy


# Executions
@router.get("/executions", response_model=list[JobExecutionResponse])
def list_executions(job_id: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(JobExecution)
    if job_id:
        q = q.filter(JobExecution.job_id == job_id)
    return q.order_by(JobExecution.started_at.desc()).limit(100).all()


# Cron Triggers
@router.get("/cron-triggers", response_model=list[CronTriggerResponse])
def list_cron_triggers(db: Session = Depends(get_db)):
    return db.query(CronTrigger).order_by(CronTrigger.created_at.desc()).all()


@router.post("/cron-triggers", response_model=CronTriggerResponse, status_code=201)
def create_cron_trigger(data: CronTriggerCreate, db: Session = Depends(get_db)):
    job = db.query(ScheduledJob).filter(ScheduledJob.id == data.job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    trigger = CronTrigger(**data.model_dump())
    db.add(trigger)
    db.commit()
    db.refresh(trigger)
    return trigger


@router.patch("/cron-triggers/{trigger_id}/toggle", response_model=CronTriggerResponse)
def toggle_cron_trigger(trigger_id: str, db: Session = Depends(get_db)):
    trigger = db.query(CronTrigger).filter(CronTrigger.id == trigger_id).first()
    if not trigger:
        raise HTTPException(status_code=404, detail="Cron trigger not found")
    trigger.is_active = not trigger.is_active
    db.commit()
    db.refresh(trigger)
    return trigger


# Recurring Workflows
@router.get("/recurring-workflows", response_model=list[RecurringWorkflowResponse])
def list_recurring_workflows(db: Session = Depends(get_db)):
    return db.query(RecurringWorkflow).order_by(RecurringWorkflow.created_at.desc()).all()


@router.post("/recurring-workflows", response_model=RecurringWorkflowResponse, status_code=201)
def create_recurring_workflow(data: RecurringWorkflowCreate, db: Session = Depends(get_db)):
    wf = RecurringWorkflow(**data.model_dump())
    db.add(wf)
    db.commit()
    db.refresh(wf)
    return wf


# Agent Routines
@router.get("/agent-routines", response_model=list[AgentRoutineResponse])
def list_agent_routines(agent_id: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(AgentRoutine)
    if agent_id:
        q = q.filter(AgentRoutine.agent_id == agent_id)
    return q.order_by(AgentRoutine.created_at.desc()).all()


@router.post("/agent-routines", response_model=AgentRoutineResponse, status_code=201)
def create_agent_routine(data: AgentRoutineCreate, db: Session = Depends(get_db)):
    routine = AgentRoutine(**data.model_dump())
    db.add(routine)
    db.commit()
    db.refresh(routine)
    return routine


@router.patch("/agent-routines/{routine_id}/toggle", response_model=AgentRoutineResponse)
def toggle_agent_routine(routine_id: str, db: Session = Depends(get_db)):
    routine = db.query(AgentRoutine).filter(AgentRoutine.id == routine_id).first()
    if not routine:
        raise HTTPException(status_code=404, detail="Agent routine not found")
    routine.is_active = not routine.is_active
    db.commit()
    db.refresh(routine)
    return routine


# Dashboard
@router.get("/dashboard", response_model=SchedulerDashboard)
def get_dashboard(db: Session = Depends(get_db)):
    today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    return SchedulerDashboard(
        total_jobs=db.query(ScheduledJob).count(),
        active_jobs=db.query(ScheduledJob).filter(ScheduledJob.status == JobStatus.active).count(),
        executions_today=db.query(JobExecution).filter(JobExecution.started_at >= today).count(),
        failed_executions_today=db.query(JobExecution).filter(
            JobExecution.started_at >= today,
            JobExecution.status == ExecutionStatus.failed,
        ).count(),
        cron_triggers_active=db.query(CronTrigger).filter(CronTrigger.is_active == True).count(),
        recurring_workflows_active=db.query(RecurringWorkflow).filter(RecurringWorkflow.is_active == True).count(),
        agent_routines_active=db.query(AgentRoutine).filter(AgentRoutine.is_active == True).count(),
    )
