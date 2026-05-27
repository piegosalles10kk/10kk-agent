const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export interface AgentCandidate {
  id: string;
  name: string;
  role: string;
  profile_data: any;
  estimated_cost_score: number;
  created_at: string;
}

export interface HireRequest {
  id: string;
  candidate_id: string;
  justification: string;
  status: 'pending' | 'approved' | 'rejected' | 'completed';
  requested_by: string | null;
  created_at: string;
  processed_at: string | null;
}

export interface FireRequest {
  id: string;
  agent_id: string;
  justification: string;
  status: 'pending' | 'approved' | 'rejected' | 'completed';
  performance_data: any;
  created_at: string;
  processed_at: string | null;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init
  });
  if (!response.ok) throw new Error(`Request failed with ${response.status}`);
  return response.json() as Promise<T>;
}

export const hiringApi = {
  getCandidates: () => request<AgentCandidate[]>("/api/hiring/candidates"),
  getHireRequests: () => request<HireRequest[]>("/api/hiring/hire-requests"),
  getFireRequests: () => request<FireRequest[]>("/api/hiring/fire-requests"),
  updateHireStatus: (id: string, status: string) => 
    request<HireRequest>(`/api/hiring/hire-requests/${id}/status?status=${status}`, { method: "PATCH" }),
  createHireRequest: (candidateId: string, justification: string) => 
    request<HireRequest>("/api/hiring/hire-requests", { 
      method: "POST", 
      body: JSON.stringify({ candidate_id: candidateId, justification }) 
    }),
};
