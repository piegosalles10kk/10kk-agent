const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export interface BootstrapStatus {
  needs_onboarding: boolean;
  has_llm: boolean;
  org_count: number;
  agent_count: number;
}

export interface OnboardingSession {
  id: string;
  status: string;
  user_context: Record<string, unknown>;
}

export interface OnboardingChatResponse {
  type: "question" | "blueprint_ready";
  message: string;
  blueprint_ready: boolean;
  collected_data: Record<string, unknown>;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail ?? `Request failed with ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export const bootstrapApi = {
  getStatus: () => request<BootstrapStatus>("/api/bootstrap/status"),
  createSession: () => request<OnboardingSession>("/api/bootstrap/sessions", {
    method: "POST",
    body: JSON.stringify({ user_context: {} })
  }),
  chatWithSession: (sessionId: string, message: string) => request<OnboardingChatResponse>(`/api/bootstrap/sessions/${sessionId}/chat`, {
    method: "POST",
    body: JSON.stringify({ message })
  }),
  generateBlueprint: (description: string) => request<any>("/api/bootstrap/generate-blueprint", {
    method: "POST",
    body: JSON.stringify({ company_description: description })
  }),
  generateSessionBlueprint: (sessionId: string, description: string) => request<any>(`/api/bootstrap/sessions/${sessionId}/generate-blueprint`, {
    method: "POST",
    body: JSON.stringify({ company_description: description, goals: [] })
  }),
  approveBlueprint: (blueprintId: string) => request<any>(`/api/bootstrap/blueprints/${blueprintId}/approve`, {
    method: "PATCH"
  }),
  applyBlueprint: (blueprintId: string) => request<any>(`/api/bootstrap/blueprints/${blueprintId}/apply`, {
    method: "POST"
  }),
};
