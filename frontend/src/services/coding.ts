const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export interface CodingProvider {
  id: string;
  name: string;
  provider_type: string;
  execution_mode: string;
  status: 'active' | 'inactive' | 'error';
  is_active: boolean;
}

export interface CodingRun {
  id: string;
  agent_id: string;
  provider_id: string;
  status: string;
  task_prompt: string;
  started_at: string | null;
  finished_at: string | null;
  exit_code: number | null;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init
  });
  if (!response.ok) throw new Error(`Request failed with ${response.status}`);
  return response.json() as Promise<T>;
}

export const codingApi = {
  getProviders: () => request<CodingProvider[]>("/api/settings/coding-agents/providers"),
  getRuns: (agentId?: string) => {
    const path = agentId ? `/api/coding-agent-runs?agent_id=${agentId}` : "/api/coding-agent-runs";
    return request<CodingRun[]>(path);
  },
  createRun: (data: any) => request<CodingRun>("/api/coding-agent-runs", {
    method: "POST",
    body: JSON.stringify(data)
  }),
};
