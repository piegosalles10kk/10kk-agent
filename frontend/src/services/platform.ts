const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export type PlatformChatMessage = {
  id: string;
  organization_id?: string | null;
  role: "user" | "assistant";
  content: string;
  tokens_used?: number | null;
  created_at: string;
};

export type AgentModelRecommendation = {
  agent_id: string;
  agent_name: string;
  role_name: string;
  team_name: string;
  current_model_id?: string | null;
  recommended_model_id?: string | null;
  recommended_model_name?: string | null;
  expected_monthly_cost_brl: number;
  performance_tier: string;
  reason: string;
};

export type ModelPlan = {
  organization_id: string;
  monthly_budget_brl: number;
  expected_total_cost_brl: number;
  recommendations: AgentModelRecommendation[];
  warnings: string[];
};

export type ModelPlanPayload = {
  monthly_budget_brl: number;
  expected_monthly_tokens_per_agent: number;
  performance_bias: "economy" | "balanced" | "performance";
};

export type PlatformSettings = {
  manager_model_id?: string | null;
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail ?? `Request failed with ${response.status}`);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export const platformApi = {
  settings: () => request<PlatformSettings>("/api/platform/settings"),
  saveSettings: (payload: PlatformSettings) =>
    request<PlatformSettings>("/api/platform/settings", {
      method: "PUT",
      body: JSON.stringify(payload)
    }),
  messages: (organizationId?: string) =>
    request<PlatformChatMessage[]>(`/api/platform/chat/messages${organizationId ? `?organization_id=${organizationId}` : ""}`),
  sendMessage: (content: string, organizationId?: string, modelId?: string) =>
    request<PlatformChatMessage[]>("/api/platform/chat/messages", {
      method: "POST",
      body: JSON.stringify({ content, organization_id: organizationId || undefined, model_id: modelId || undefined })
    }),
  modelPlan: (organizationId: string, payload: ModelPlanPayload) =>
    request<ModelPlan>(`/api/platform/organizations/${organizationId}/model-plan`, {
      method: "POST",
      body: JSON.stringify(payload)
    }),
  applyModelPlan: (organizationId: string, payload: ModelPlanPayload) =>
    request<ModelPlan>(`/api/platform/organizations/${organizationId}/model-plan/apply`, {
      method: "POST",
      body: JSON.stringify(payload)
    }),
  clearChat: (organizationId?: string) =>
    request<void>(`/api/platform/chat/messages${organizationId ? `?organization_id=${organizationId}` : ""}`, {
      method: "DELETE"
    })
};
