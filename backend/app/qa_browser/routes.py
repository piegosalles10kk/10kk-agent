from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime

from app.database import get_db
from app.qa_browser.models import BrowserTestPlan, BrowserTestRun, BrowserArtifact, TestRunStatus
from app.qa_browser.schemas import (
    BrowserTestPlanCreate, BrowserTestPlanResponse, 
    BrowserTestRunResponse, BrowserArtifactResponse
)

router = APIRouter(prefix="/api/browser-tests", tags=["qa_browser"])

@router.get("/plans", response_model=list[BrowserTestPlanResponse])
def list_plans(db: Session = Depends(get_db)):
    return db.query(BrowserTestPlan).all()

@router.post("/plans", response_model=BrowserTestPlanResponse, status_code=201)
def create_plan(data: BrowserTestPlanCreate, db: Session = Depends(get_db)):
    plan = BrowserTestPlan(**data.model_dump())
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return plan

@router.get("/runs", response_model=list[BrowserTestRunResponse])
def list_runs(plan_id: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(BrowserTestRun)
    if plan_id:
        q = q.filter(BrowserTestRun.plan_id == plan_id)
    return q.order_by(BrowserTestRun.started_at.desc()).all()

@router.post("/plans/{plan_id}/run", response_model=BrowserTestRunResponse)
def trigger_run(plan_id: str, db: Session = Depends(get_db)):
    plan = db.query(BrowserTestPlan).filter(BrowserTestPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Test plan not found")
    
    run = BrowserTestRun(
        plan_id=plan_id,
        status=TestRunStatus.running,
        started_at=datetime.utcnow()
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run

@router.get("/runs/{run_id}/artifacts", response_model=list[BrowserArtifactResponse])
def list_artifacts(run_id: str, db: Session = Depends(get_db)):
    return db.query(BrowserArtifact).filter(BrowserArtifact.run_id == run_id).all()
