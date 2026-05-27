from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict
from app.scheduler.models import JobStatus, ExecutionStatus, RetryStrategy


class ScheduledJobCreate(BaseModel):
    name: str
    description: str = ""
    cron_expression: Optional[str] = None
    interval_seconds: Optional[int] = None
    graph_version_id: Optional[str] = None
    agent_id: Optional[str] = None
    status: JobStatus = JobStatus.active


class ScheduledJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: str
    cron_expression: Optional[str]
    interval_seconds: Optional[int]
    graph_version_id: Optional[str]
    agent_id: Optional[str]
    status: JobStatus
    next_run_at: Optional[datetime]
    last_run_at: Optional[datetime]
    created_at: datetime


class JobRetryPolicyCreate(BaseModel):
    max_retries: int = 3
    retry_delay_seconds: int = 60
    strategy: RetryStrategy = RetryStrategy.fixed


class JobRetryPolicyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    job_id: str
    max_retries: int
    retry_delay_seconds: int
    strategy: RetryStrategy
    created_at: datetime


class JobExecutionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    job_id: str
    status: ExecutionStatus
    started_at: Optional[datetime]
    finished_at: Optional[datetime]
    result: Optional[str]
    error: Optional[str]
    attempt_number: int


class CronTriggerCreate(BaseModel):
    job_id: str
    expression: str
    timezone: str = "UTC"
    is_active: bool = True


class CronTriggerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    job_id: str
    expression: str
    timezone: str
    is_active: bool
    last_triggered_at: Optional[datetime]
    created_at: datetime


class RecurringWorkflowCreate(BaseModel):
    name: str
    graph_version_id: Optional[str] = None
    schedule_expression: str
    is_active: bool = True


class RecurringWorkflowResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    graph_version_id: Optional[str]
    schedule_expression: str
    is_active: bool
    last_run_at: Optional[datetime]
    run_count: int
    created_at: datetime


class AgentRoutineCreate(BaseModel):
    agent_id: str
    name: str
    description: str = ""
    schedule_expression: str
    task_prompt: str = ""
    is_active: bool = True


class AgentRoutineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    agent_id: str
    name: str
    description: str
    schedule_expression: str
    task_prompt: str
    is_active: bool
    last_run_at: Optional[datetime]
    created_at: datetime


class SchedulerDashboard(BaseModel):
    total_jobs: int
    active_jobs: int
    executions_today: int
    failed_executions_today: int
    cron_triggers_active: int = 0
    recurring_workflows_active: int = 0
    agent_routines_active: int = 0
