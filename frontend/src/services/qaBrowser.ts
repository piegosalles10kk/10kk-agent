const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export interface BrowserTestPlan {
  id: string;
  name: string;
  description: string | null;
  target_url: string;
  steps_json: Array<{
    action: string;
    selector?: string;
    value?: string;
  }>;
  created_at: string;
}

export interface BrowserTestRun {
  id: string;
  plan_id: string;
  agent_run_id: string | null;
  status: 'pending' | 'running' | 'passed' | 'failed' | 'aborted';
  started_at: string | null;
  finished_at: string | null;
  summary: string | null;
}

export interface BrowserArtifact {
  id: string;
  artifact_type: 'screenshot' | 'video' | 'log' | 'network';
  file_path: string;
  created_at: string;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init
  });
  if (!response.ok) throw new Error(`Request failed with ${response.status}`);
  return response.json() as Promise<T>;
}

export const qaApi = {
  getPlans: () => request<BrowserTestPlan[]>("/api/browser-tests/plans"),
  createPlan: (payload: Partial<BrowserTestPlan>) => 
    request<BrowserTestPlan>("/api/browser-tests/plans", { method: "POST", body: JSON.stringify(payload) }),
  getRuns: (planId?: string) => {
    const path = planId ? `/api/browser-tests/runs?plan_id=${planId}` : "/api/browser-tests/runs";
    return request<BrowserTestRun[]>(path);
  },
  triggerRun: (planId: string) => 
    request<BrowserTestRun>(`/api/browser-tests/plans/${planId}/run`, { method: "POST" }),
  getArtifacts: (runId: string) => 
    request<BrowserArtifact[]>(`/api/browser-tests/runs/${runId}/artifacts`),
};
