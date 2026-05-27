const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export type ProviderType =
  | "openai"
  | "anthropic"
  | "gemini"
  | "deepseek"
  | "ollama"
  | "custom_openai";

export type LLMProvider = {
  id: string;
  name: string;
  provider_type: ProviderType;
  masked_api_key: string | null;
  base_url: string | null;
  status: "unvalidated" | "valid" | "invalid" | "disabled";
  is_enabled: boolean;
  last_validation_error: string | null;
  models: LLMModel[];
};

export type LLMModel = {
  id: string;
  provider_id: string;
  provider_name: string;
  model_name: string;
  display_name: string;
  context_window: number | null;
  supports_json: boolean;
  is_enabled: boolean;
  is_available: boolean;
  is_default: boolean;
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init
  });
  if (!response.ok) {
    let detail = `Request failed with ${response.status}`;
    try {
      const body = await response.json();
      if (body.detail) detail = body.detail;
    } catch { /* ignore parse errors */ }
    throw new Error(detail);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return response.json() as Promise<T>;
}

export function listProviders() {
  return request<LLMProvider[]>("/api/settings/llm/providers");
}

export function createProvider(payload: {
  name: string;
  provider_type: ProviderType;
  api_key?: string;
  base_url?: string;
}) {
  return request<LLMProvider>("/api/settings/llm/providers", {
    method: "POST",
    body: JSON.stringify(payload)
  });
}

export function validateProvider(providerId: string) {
  return request(`/api/settings/llm/providers/${providerId}/validate`, { method: "POST" });
}

export function syncModels(providerId: string) {
  return request(`/api/settings/llm/providers/${providerId}/sync-models`, { method: "POST" });
}

export function listModels() {
  return request<LLMModel[]>("/api/settings/llm/models");
}

export function setDefaultModel(modelId: string) {
  return request<LLMModel>(`/api/settings/llm/models/${modelId}/set-default`, {
    method: "POST"
  });
}

export function updateModel(modelId: string, payload: { is_enabled: boolean }) {
  return request<LLMModel>(`/api/settings/llm/models/${modelId}`, {
    method: "PATCH",
    body: JSON.stringify(payload)
  });
}

