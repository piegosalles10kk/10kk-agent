const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export interface SystemMetric {
  id: string;
  name: string;
  metric_name?: string;
  value: number;
  unit: string | null;
  timestamp: string;
}

export interface AgentMetric {
  id: string;
  agent_id: string;
  metric_name?: string;
  value?: number;
  tasks_completed: number;
  tokens_used: number;
  success_rate: number;
  period_start: string;
  period_end: string;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init
  });
  if (!response.ok) throw new Error(`Request failed with ${response.status}`);
  return response.json() as Promise<T>;
}

export const observabilityApi = {
  getSystemMetrics: (name?: string) => {
    const path = name ? `/api/observability/metrics/system?name=${name}` : "/api/observability/metrics/system";
    return request<SystemMetric[]>(path);
  },
  getAgentMetrics: (agentId?: string) => {
    const path = agentId ? `/api/observability/metrics/agents?agent_id=${agentId}` : "/api/observability/metrics/agents";
    return request<AgentMetric[]>(path);
  }
};
