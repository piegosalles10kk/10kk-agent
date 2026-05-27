from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.monitors.models import Monitor, MonitorRun
from app.monitors.schemas import MonitorCreate, MonitorRead, MonitorRunRead, MonitorUpdate
from app.monitors.service import run_monitor

router = APIRouter(prefix="/api/monitors", tags=["monitors"])


def _require(db: Session, monitor_id: str) -> Monitor:
    m = db.query(Monitor).filter(Monitor.id == monitor_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Monitor not found")
    return m


@router.get("", response_model=list[MonitorRead])
def list_monitors(project_id: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(Monitor)
    if project_id:
        q = q.filter(Monitor.project_id == project_id)
    return q.all()


@router.post("", response_model=MonitorRead, status_code=201)
def create_monitor(data: MonitorCreate, db: Session = Depends(get_db)):
    import json

    try:
        json.loads(data.connection_config)
    except json.JSONDecodeError:
        raise HTTPException(status_code=422, detail="connection_config must be valid JSON")

    monitor = Monitor(**data.model_dump())
    db.add(monitor)
    db.commit()
    db.refresh(monitor)
    return monitor


@router.get("/{monitor_id}", response_model=MonitorRead)
def get_monitor(monitor_id: str, db: Session = Depends(get_db)):
    return _require(db, monitor_id)


@router.patch("/{monitor_id}", response_model=MonitorRead)
def update_monitor(monitor_id: str, data: MonitorUpdate, db: Session = Depends(get_db)):
    monitor = _require(db, monitor_id)
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(monitor, field, value)
    db.commit()
    db.refresh(monitor)
    return monitor


@router.delete("/{monitor_id}", status_code=204)
def delete_monitor(monitor_id: str, db: Session = Depends(get_db)):
    monitor = _require(db, monitor_id)
    db.delete(monitor)
    db.commit()


@router.post("/{monitor_id}/run", response_model=MonitorRunRead)
def trigger_monitor(monitor_id: str, db: Session = Depends(get_db)):
    monitor = _require(db, monitor_id)
    if monitor.status == "paused":
        raise HTTPException(status_code=400, detail="Monitor is paused")
    return run_monitor(db, monitor)


@router.get("/{monitor_id}/runs", response_model=list[MonitorRunRead])
def list_runs(monitor_id: str, db: Session = Depends(get_db)):
    _require(db, monitor_id)
    return (
        db.query(MonitorRun)
        .filter(MonitorRun.monitor_id == monitor_id)
        .order_by(MonitorRun.ran_at.desc())
        .all()
    )
