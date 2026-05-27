from pydantic import BaseModel, Field

from app.llm.models import ProviderStatus, ProviderType


class LLMProviderCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    provider_type: ProviderType
    api_key: str | None = Field(default=None, min_length=1)
    base_url: str | None = Field(default=None, max_length=500)
    is_enabled: bool = True


class LLMProviderUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    api_key: str | None = Field(default=None, min_length=1)
    base_url: str | None = Field(default=None, max_length=500)
    is_enabled: bool | None = None


class LLMProviderRead(BaseModel):
    id: str
    name: str
    provider_type: ProviderType
    masked_api_key: str | None
    base_url: str | None
    status: ProviderStatus
    is_enabled: bool
    last_validation_error: str | None
    models: list["LLMModelRead"] = []


class LLMModelRead(BaseModel):
    id: str
    provider_id: str
    provider_name: str
    model_name: str
    display_name: str
    context_window: int | None
    supports_json: bool
    is_enabled: bool
    is_available: bool
    is_default: bool


class LLMModelUpdate(BaseModel):
    is_enabled: bool | None = None


class ProviderValidationRead(BaseModel):
    provider_id: str
    status: ProviderStatus
    message: str
    discovered_models: list[LLMModelRead]


class ModelSyncRead(BaseModel):
    provider_id: str
    models_created: int
    models_updated: int
    models_removed: int
    models: list[LLMModelRead]

