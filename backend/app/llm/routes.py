from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.llm.models import LLMModel, LLMProvider, ProviderStatus
from app.llm.schemas import (
    LLMModelRead,
    LLMModelUpdate,
    LLMProviderCreate,
    LLMProviderRead,
    LLMProviderUpdate,
    ModelSyncRead,
    ProviderValidationRead,
)
from app.llm.service import (
    create_provider,
    model_to_read,
    provider_to_read,
    set_default_model,
    sync_provider_models,
    validate_provider,
)
from app.security import encrypt_secret

router = APIRouter(tags=["llm-settings"])


def get_provider_or_404(db: Session, provider_id: str) -> LLMProvider:
    provider = db.get(LLMProvider, provider_id)
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")
    return provider


def get_model_or_404(db: Session, model_id: str) -> LLMModel:
    model = db.get(LLMModel, model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    return model


@router.get("/providers", response_model=list[LLMProviderRead])
def list_providers(db: Session = Depends(get_db)):
    providers = db.scalars(select(LLMProvider).order_by(LLMProvider.created_at)).all()
    return [provider_to_read(provider) for provider in providers]


@router.post("/providers", response_model=LLMProviderRead, status_code=201)
def post_provider(payload: LLMProviderCreate, db: Session = Depends(get_db)):
    provider = create_provider(
        db,
        name=payload.name,
        provider_type=payload.provider_type,
        api_key=payload.api_key,
        base_url=payload.base_url,
        is_enabled=payload.is_enabled,
    )
    validate_provider(db, provider)
    if provider.status != ProviderStatus.valid:
        error_msg = provider.last_validation_error or "Provider validation failed"
        db.delete(provider)
        db.commit()
        raise HTTPException(status_code=422, detail=error_msg)
    return provider_to_read(provider)


@router.get("/providers/{provider_id}", response_model=LLMProviderRead)
def read_provider(provider_id: str, db: Session = Depends(get_db)):
    return provider_to_read(get_provider_or_404(db, provider_id))


@router.patch("/providers/{provider_id}", response_model=LLMProviderRead)
def patch_provider(provider_id: str, payload: LLMProviderUpdate, db: Session = Depends(get_db)):
    provider = get_provider_or_404(db, provider_id)
    if payload.name is not None:
        provider.name = payload.name
    if payload.api_key is not None:
        provider.encrypted_api_key = encrypt_secret(payload.api_key)
        provider.status = ProviderStatus.unvalidated
    if payload.base_url is not None:
        provider.base_url = payload.base_url
        provider.status = ProviderStatus.unvalidated
    if payload.is_enabled is not None:
        provider.is_enabled = payload.is_enabled
        if not payload.is_enabled:
            provider.status = ProviderStatus.disabled
    db.commit()
    db.refresh(provider)
    return provider_to_read(provider)


@router.delete("/providers/{provider_id}", status_code=204)
def delete_provider(provider_id: str, db: Session = Depends(get_db)):
    provider = get_provider_or_404(db, provider_id)
    db.delete(provider)
    db.commit()
    return None


@router.post("/providers/{provider_id}/validate", response_model=ProviderValidationRead)
def post_validate_provider(provider_id: str, db: Session = Depends(get_db)):
    provider = get_provider_or_404(db, provider_id)
    models = validate_provider(db, provider)
    message = (
        "Provider validation succeeded"
        if provider.status == ProviderStatus.valid
        else provider.last_validation_error or "Provider validation failed"
    )
    return ProviderValidationRead(
        provider_id=provider.id,
        status=provider.status,
        message=message,
        discovered_models=[model_to_read(model) for model in models],
    )


@router.post("/providers/{provider_id}/sync-models", response_model=ModelSyncRead)
def post_sync_models(provider_id: str, db: Session = Depends(get_db)):
    provider = get_provider_or_404(db, provider_id)
    if provider.status != ProviderStatus.valid:
        raise HTTPException(status_code=409, detail="Provider must be valid before model sync")
    created, updated, removed, models = sync_provider_models(db, provider)
    return ModelSyncRead(
        provider_id=provider.id,
        models_created=created,
        models_updated=updated,
        models_removed=removed,
        models=[model_to_read(model) for model in models],
    )


@router.get("/models", response_model=list[LLMModelRead])
def list_models(db: Session = Depends(get_db)):
    models = db.scalars(select(LLMModel).order_by(LLMModel.created_at)).all()
    return [model_to_read(model) for model in models]


@router.patch("/models/{model_id}", response_model=LLMModelRead)
def patch_model(model_id: str, payload: LLMModelUpdate, db: Session = Depends(get_db)):
    model = get_model_or_404(db, model_id)
    if payload.is_enabled is not None:
        model.is_enabled = payload.is_enabled
    db.commit()
    db.refresh(model)
    return model_to_read(model)


@router.post("/models/{model_id}/set-default", response_model=LLMModelRead)
def post_set_default_model(model_id: str, db: Session = Depends(get_db)):
    model = get_model_or_404(db, model_id)
    return model_to_read(set_default_model(db, model))

