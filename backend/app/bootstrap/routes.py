from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.bootstrap.models import (
    BlueprintStatus, BootstrapRunStatus, CompanyBlueprint, CompanyBlueprintDiagram,
    CompanyBootstrapRun, ModelOptimizationRun, OnboardingMessage, OnboardingSession,
    OnboardingStatus,
)
from app.bootstrap.schemas import (
    BootstrapStatusResponse,
    CompanyBlueprintCreate, CompanyBlueprintDiagramCreate, CompanyBlueprintDiagramResponse,
    CompanyBlueprintResponse, CompanyBootstrapRunResponse,
    GenerateBlueprintRequest,
    ModelOptimizationRunCreate, ModelOptimizationRunResponse,
    OnboardingChatRequest, OnboardingChatResponse,
    OnboardingMessageCreate, OnboardingMessageResponse,
    OnboardingSessionCreate, OnboardingSessionResponse,
)
from app.bootstrap.service import BootstrapOrchestrator

router = APIRouter(prefix="/api/bootstrap", tags=["bootstrap"])


# --- System Status ---

@router.get("/status", response_model=BootstrapStatusResponse)
def get_status(db: Session = Depends(get_db)):
    orchestrator = BootstrapOrchestrator(db)
    return orchestrator.check_system_status()


# --- Onboarding Sessions ---

@router.post("/sessions", response_model=OnboardingSessionResponse, status_code=201)
def create_session(data: OnboardingSessionCreate, db: Session = Depends(get_db)):
    session = OnboardingSession(**data.model_dump())
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


@router.get("/sessions", response_model=list[OnboardingSessionResponse])
def list_sessions(db: Session = Depends(get_db)):
    return db.query(OnboardingSession).order_by(OnboardingSession.created_at.desc()).all()


@router.get("/sessions/{session_id}", response_model=OnboardingSessionResponse)
def get_session(session_id: str, db: Session = Depends(get_db)):
    session = db.query(OnboardingSession).filter(OnboardingSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


@router.patch("/sessions/{session_id}/complete", response_model=OnboardingSessionResponse)
def complete_session(session_id: str, db: Session = Depends(get_db)):
    session = db.query(OnboardingSession).filter(OnboardingSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    session.status = OnboardingStatus.completed
    session.completed_at = datetime.utcnow()
    db.commit()
    db.refresh(session)
    return session


# --- Onboarding Messages ---

@router.get("/sessions/{session_id}/messages", response_model=list[OnboardingMessageResponse])
def list_messages(session_id: str, db: Session = Depends(get_db)):
    session = db.query(OnboardingSession).filter(OnboardingSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return db.query(OnboardingMessage).filter(OnboardingMessage.session_id == session_id).order_by(OnboardingMessage.created_at).all()


@router.post("/sessions/{session_id}/messages", response_model=OnboardingMessageResponse, status_code=201)
def add_message(session_id: str, data: OnboardingMessageCreate, db: Session = Depends(get_db)):
    session = db.query(OnboardingSession).filter(OnboardingSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    message = OnboardingMessage(session_id=session_id, **data.model_dump())
    db.add(message)
    db.commit()
    db.refresh(message)
    return message


@router.post("/sessions/{session_id}/chat", response_model=OnboardingChatResponse)
def chat_with_session(session_id: str, data: OnboardingChatRequest, db: Session = Depends(get_db)):
    session = db.query(OnboardingSession).filter(OnboardingSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    orchestrator = BootstrapOrchestrator(db)
    try:
        result = orchestrator.chat_onboarding(session_id, data.message)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))

    session.user_context = {**(session.user_context or {}), "collected_data": result.get("collected_data", {})}
    blueprint_id = None
    if result.get("blueprint_ready"):
        collected = result.get("collected_data", {})
        session.user_context = {**(session.user_context or {}), "blueprint_ready": True, "collected_data": collected}
    db.commit()
    return OnboardingChatResponse(**result, blueprint_id=blueprint_id)


# --- Blueprint Generation ---

@router.post("/sessions/{session_id}/generate-blueprint", response_model=CompanyBlueprintResponse, status_code=201)
def generate_blueprint_from_session(session_id: str, data: GenerateBlueprintRequest, db: Session = Depends(get_db)):
    session = db.query(OnboardingSession).filter(OnboardingSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    context = session.user_context or {}
    if not context.get("blueprint_ready") and not context.get("collected_data"):
        raise HTTPException(status_code=409, detail="Blueprint is not ready yet. Continue the onboarding chat first.")

    collected = context.get("collected_data") or {}
    description = data.company_description or collected.get("company_name", "")
    goals = data.goals or [collected.get("program_function", "")]

    orchestrator = BootstrapOrchestrator(db)
    try:
        raw = orchestrator.generate_blueprint(
            (
                f"Empresa: {collected.get('company_name', description)}. "
                f"Segmento: {collected.get('segment', '')}. "
                f"Funcao do sistema de IA: {collected.get('program_function', '')}. "
                f"Dores: {', '.join(collected.get('main_pain_points', []))}. "
                f"Departamentos prioritarios: {', '.join(collected.get('priority_departments', []))}. "
                f"Tamanho alvo: {collected.get('team_size_target', '')} agentes."
            ),
            " ".join(goals),
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))

    blueprint = CompanyBlueprint(
        session_id=session_id,
        org_name=raw.get("org_name", collected.get("company_name") or description[:80]),
        description=description,
        departments=raw.get("departments", []),
        goals=goals,
    )
    db.add(blueprint)
    db.commit()
    db.refresh(blueprint)
    return blueprint


@router.post("/generate-blueprint", response_model=CompanyBlueprintResponse, status_code=201)
def generate_blueprint_standalone(data: GenerateBlueprintRequest, db: Session = Depends(get_db)):
    orchestrator = BootstrapOrchestrator(db)
    try:
        raw = orchestrator.generate_blueprint(data.company_description, " ".join(data.goals))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    blueprint = CompanyBlueprint(
        org_name=raw.get("org_name", data.company_description[:80]),
        description=data.company_description,
        departments=raw.get("departments", []),
        goals=data.goals,
    )
    db.add(blueprint)
    db.commit()
    db.refresh(blueprint)
    return blueprint


# --- Company Blueprints ---

@router.get("/blueprints", response_model=list[CompanyBlueprintResponse])
def list_blueprints(db: Session = Depends(get_db)):
    return db.query(CompanyBlueprint).order_by(CompanyBlueprint.created_at.desc()).all()


@router.get("/blueprints/{blueprint_id}", response_model=CompanyBlueprintResponse)
def get_blueprint(blueprint_id: str, db: Session = Depends(get_db)):
    bp = db.query(CompanyBlueprint).filter(CompanyBlueprint.id == blueprint_id).first()
    if not bp:
        raise HTTPException(status_code=404, detail="Blueprint not found")
    return bp


@router.post("/blueprints", response_model=CompanyBlueprintResponse, status_code=201)
def create_blueprint(data: CompanyBlueprintCreate, db: Session = Depends(get_db)):
    bp = CompanyBlueprint(**data.model_dump())
    db.add(bp)
    db.commit()
    db.refresh(bp)
    return bp


@router.patch("/blueprints/{blueprint_id}/approve", response_model=CompanyBlueprintResponse)
def approve_blueprint(blueprint_id: str, db: Session = Depends(get_db)):
    bp = db.query(CompanyBlueprint).filter(CompanyBlueprint.id == blueprint_id).first()
    if not bp:
        raise HTTPException(status_code=404, detail="Blueprint not found")
    bp.status = BlueprintStatus.approved
    bp.approved_at = datetime.utcnow()
    db.commit()
    db.refresh(bp)
    return bp


@router.patch("/blueprints/{blueprint_id}/reject", response_model=CompanyBlueprintResponse)
def reject_blueprint(blueprint_id: str, db: Session = Depends(get_db)):
    bp = db.query(CompanyBlueprint).filter(CompanyBlueprint.id == blueprint_id).first()
    if not bp:
        raise HTTPException(status_code=404, detail="Blueprint not found")
    bp.status = BlueprintStatus.rejected
    db.commit()
    db.refresh(bp)
    return bp


# --- Blueprint Diagrams ---

@router.get("/blueprints/{blueprint_id}/diagrams", response_model=list[CompanyBlueprintDiagramResponse])
def list_diagrams(blueprint_id: str, db: Session = Depends(get_db)):
    bp = db.query(CompanyBlueprint).filter(CompanyBlueprint.id == blueprint_id).first()
    if not bp:
        raise HTTPException(status_code=404, detail="Blueprint not found")
    return db.query(CompanyBlueprintDiagram).filter(CompanyBlueprintDiagram.blueprint_id == blueprint_id).all()


@router.post("/blueprints/{blueprint_id}/diagrams", response_model=CompanyBlueprintDiagramResponse, status_code=201)
def add_diagram(blueprint_id: str, data: CompanyBlueprintDiagramCreate, db: Session = Depends(get_db)):
    bp = db.query(CompanyBlueprint).filter(CompanyBlueprint.id == blueprint_id).first()
    if not bp:
        raise HTTPException(status_code=404, detail="Blueprint not found")
    diagram = CompanyBlueprintDiagram(blueprint_id=blueprint_id, **data.model_dump())
    db.add(diagram)
    db.commit()
    db.refresh(diagram)
    return diagram


# --- Bootstrap Runs ---

@router.post("/blueprints/{blueprint_id}/apply", response_model=CompanyBootstrapRunResponse, status_code=201)
def apply_blueprint(blueprint_id: str, db: Session = Depends(get_db)):
    bp = db.query(CompanyBlueprint).filter(CompanyBlueprint.id == blueprint_id).first()
    if not bp:
        raise HTTPException(status_code=404, detail="Blueprint not found")
    if bp.status != BlueprintStatus.approved:
        raise HTTPException(status_code=400, detail="Blueprint must be approved before applying")

    run = CompanyBootstrapRun(
        blueprint_id=blueprint_id,
        status=BootstrapRunStatus.running,
        started_at=datetime.utcnow(),
    )
    db.add(run)
    db.flush()

    # Apply the blueprint using the orchestrator
    orchestrator = BootstrapOrchestrator(db)
    try:
        result = orchestrator.apply_blueprint_sync(bp)
        run.entities_created = result
        run.status = BootstrapRunStatus.completed
        run.finished_at = datetime.utcnow()
        bp.status = BlueprintStatus.applied
    except Exception as e:
        run.status = BootstrapRunStatus.failed
        run.errors = [str(e)]
        run.finished_at = datetime.utcnow()

    db.commit()
    db.refresh(run)
    return run


@router.get("/bootstrap-runs/{run_id}", response_model=CompanyBootstrapRunResponse)
def get_bootstrap_run(run_id: str, db: Session = Depends(get_db)):
    run = db.query(CompanyBootstrapRun).filter(CompanyBootstrapRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Bootstrap run not found")
    return run


@router.get("/bootstrap-runs", response_model=list[CompanyBootstrapRunResponse])
def list_bootstrap_runs(db: Session = Depends(get_db)):
    return db.query(CompanyBootstrapRun).order_by(CompanyBootstrapRun.created_at.desc()).all()


# --- Model Optimization Runs ---

@router.post("/optimization-runs", response_model=ModelOptimizationRunResponse, status_code=201)
def create_optimization_run(data: ModelOptimizationRunCreate, db: Session = Depends(get_db)):
    run = ModelOptimizationRun(**data.model_dump())
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


@router.get("/optimization-runs", response_model=list[ModelOptimizationRunResponse])
def list_optimization_runs(db: Session = Depends(get_db)):
    return db.query(ModelOptimizationRun).order_by(ModelOptimizationRun.created_at.desc()).all()
