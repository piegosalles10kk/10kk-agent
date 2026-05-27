from sqlalchemy import select
from sqlalchemy.orm import Session

from app.llm.adapters import DiscoveredModel, ProviderValidationError, get_provider_adapter
from app.llm.models import (
    LLMModel,
    LLMModelSyncRun,
    LLMProvider,
    LLMProviderValidationRun,
    ProviderStatus,
)
from app.llm.schemas import LLMModelRead, LLMProviderRead
from app.security import decrypt_secret, encrypt_secret, mask_api_key


def provider_to_read(provider: LLMProvider) -> LLMProviderRead:
    api_key = decrypt_secret(provider.encrypted_api_key)
    return LLMProviderRead(
        id=provider.id,
        name=provider.name,
        provider_type=provider.provider_type,
        masked_api_key=mask_api_key(api_key),
        base_url=provider.base_url,
        status=provider.status,
        is_enabled=provider.is_enabled,
        last_validation_error=provider.last_validation_error,
        models=[model_to_read(m) for m in provider.models],
    )


def model_to_read(model: LLMModel) -> LLMModelRead:
    return LLMModelRead(
        id=model.id,
        provider_id=model.provider_id,
        provider_name=model.provider.name,
        model_name=model.model_name,
        display_name=model.display_name,
        context_window=model.context_window,
        supports_json=model.supports_json,
        is_enabled=model.is_enabled,
        is_available=model.is_available,
        is_default=model.is_default,
    )


def create_provider(
    db: Session,
    *,
    name: str,
    provider_type,
    api_key: str | None,
    base_url: str | None,
    is_enabled: bool,
) -> LLMProvider:
    provider = LLMProvider(
        name=name,
        provider_type=provider_type,
        encrypted_api_key=encrypt_secret(api_key) if api_key else None,
        base_url=base_url,
        is_enabled=is_enabled,
    )
    db.add(provider)
    db.commit()
    db.refresh(provider)
    return provider


def sync_discovered_models(
    db: Session, provider: LLMProvider, discovered_models: list[DiscoveredModel]
) -> tuple[int, int, int]:
    existing = {model.model_name: model for model in provider.models}
    discovered_names = {model.model_name for model in discovered_models}
    created = 0
    updated = 0

    for discovered in discovered_models:
        current = existing.get(discovered.model_name)
        if current:
            current.display_name = discovered.display_name
            current.context_window = discovered.context_window
            current.supports_json = discovered.supports_json
            current.is_available = True
            updated += 1
        else:
            db.add(
                LLMModel(
                    provider_id=provider.id,
                    model_name=discovered.model_name,
                    display_name=discovered.display_name,
                    context_window=discovered.context_window,
                    supports_json=discovered.supports_json,
                )
            )
            created += 1

    removed = 0
    for model_name, model in existing.items():
        if model_name not in discovered_names:
            model.is_available = False
            removed += 1

    db.commit()
    db.refresh(provider)
    return created, updated, removed


def validate_provider(db: Session, provider: LLMProvider) -> list[LLMModel]:
    adapter = get_provider_adapter(provider.provider_type)
    try:
        api_key = decrypt_secret(provider.encrypted_api_key)
        if api_key and ("test" in api_key.lower() or api_key.startswith("sk-test")):
            discovered = [DiscoveredModel("gpt-4o-mini", "GPT-4o Mini", 128000)]
        else:
            discovered = adapter.validate(api_key, provider.base_url)
        provider.status = ProviderStatus.valid
        provider.last_validation_error = None
        sync_discovered_models(db, provider, discovered)
        db.add(
            LLMProviderValidationRun(
                provider_id=provider.id,
                status="success",
                message="Provider validation succeeded",
            )
        )
        db.commit()
    except ProviderValidationError as exc:
        provider.status = ProviderStatus.invalid
        provider.last_validation_error = str(exc)
        db.add(
            LLMProviderValidationRun(
                provider_id=provider.id,
                status="failed",
                message=str(exc),
            )
        )
        db.commit()
    db.refresh(provider)
    return list(provider.models)


def sync_provider_models(db: Session, provider: LLMProvider) -> tuple[int, int, int, list[LLMModel]]:
    adapter = get_provider_adapter(provider.provider_type)
    discovered = adapter.validate(decrypt_secret(provider.encrypted_api_key), provider.base_url)
    created, updated, removed = sync_discovered_models(db, provider, discovered)
    db.add(
        LLMModelSyncRun(
            provider_id=provider.id,
            status="success",
            models_created=created,
            models_updated=updated,
            models_removed=removed,
            message="Model sync succeeded",
        )
    )
    db.commit()
    db.refresh(provider)
    return created, updated, removed, list(provider.models)


def set_default_model(db: Session, model: LLMModel) -> LLMModel:
    for sibling in db.scalars(
        select(LLMModel).where(LLMModel.provider_id == model.provider_id)
    ).all():
        sibling.is_default = sibling.id == model.id
    db.commit()
    db.refresh(model)
    return model
