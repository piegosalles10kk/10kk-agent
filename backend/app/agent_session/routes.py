from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent_session.models import AgentSession, AgentSessionParticipant, AgentSessionStatus
from app.agent_session.schemas import AgentSessionCreate, AgentSessionRead
from app.agent_session.service import AgentSessionService
from app.database import get_db
from app.organization.models import Agent

router = APIRouter(prefix="/api/agent-sessions", tags=["agent-sessions"])


def _require(db, model, entity_id, name):
    obj = db.get(model, entity_id)
    if not obj:
        raise HTTPException(status_code=404, detail=f"{name} not found")
    return obj


@router.get("", response_model=list[AgentSessionRead])
def list_sessions(organization_id: str | None = None, db: Session = Depends(get_db)):
    query = select(AgentSession).order_by(AgentSession.created_at.desc())
    if organization_id:
        query = query.where(AgentSession.organization_id == organization_id)
    return db.scalars(query).all()


@router.post("", response_model=AgentSessionRead, status_code=201)
def create_session(payload: AgentSessionCreate, db: Session = Depends(get_db)):
    session = AgentSession(
        topic=payload.topic,
        goal=payload.goal,
        context=payload.context,
        organization_id=payload.organization_id,
        pipeline_stage_id=payload.pipeline_stage_id,
        max_rounds=payload.max_rounds,
    )
    db.add(session)
    db.flush()
    for agent_id in payload.agent_ids:
        agent = db.get(Agent, agent_id)
        if not agent:
            raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")
        db.add(AgentSessionParticipant(session_id=session.id, agent_id=agent_id))
    db.commit()
    db.refresh(session)
    return session


@router.get("/{session_id}", response_model=AgentSessionRead)
def get_session(session_id: str, db: Session = Depends(get_db)):
    return _require(db, AgentSession, session_id, "AgentSession")


@router.post("/{session_id}/run", response_model=AgentSessionRead)
def run_session(session_id: str, db: Session = Depends(get_db)):
    from app.platform.routes import _ws

    session = _require(db, AgentSession, session_id, "AgentSession")
    if session.status not in (AgentSessionStatus.active,):
        raise HTTPException(status_code=400, detail=f"Session is already {session.status}")

    service = AgentSessionService(db, ws_emit=_ws.emit)
    service.run(session)
    db.commit()
    db.refresh(session)
    return session
