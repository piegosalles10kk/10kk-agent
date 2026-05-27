from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel
from app.qa_browser.models import TestRunStatus

class BrowserTestPlanBase(BaseModel):
    name: str
    description: Optional[str] = None
    target_url: str
    steps_json: List[Dict[str, Any]] = []

class BrowserTestPlanCreate(BrowserTestPlanBase):
    pass

class BrowserTestPlanResponse(BrowserTestPlanBase):
    id: str
    created_at: datetime

    class Config:
        from_attributes = True

class BrowserTestRunResponse(BaseModel):
    id: str
    plan_id: str
    agent_run_id: Optional[str] = None
    status: TestRunStatus
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    summary: Optional[str] = None

    class Config:
        from_attributes = True

class BrowserArtifactResponse(BaseModel):
    id: str
    artifact_type: str
    file_path: str
    created_at: datetime

    class Config:
        from_attributes = True
