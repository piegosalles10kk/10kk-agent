const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export interface HumanQuestion {
  id: string;
  workflow_run_id: string | null;
  agent_run_id: string | null;
  question: string;
  context: string;
  status: 'pending' | 'answered' | 'expired';
  answer: string | null;
  asked_at: string;
  answered_at: string | null;
}

export interface ApprovalRequest {
  id: string;
  workflow_run_id: string | null;
  agent_run_id: string | null;
  action_type: string;
  description: string;
  risk_level: 'low' | 'medium' | 'high' | 'critical';
  status: 'pending' | 'approved' | 'rejected' | 'expired';
  requested_by: string;
  decision_reason: string;
  created_at: string;
  decided_at: string | null;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init
  });
  if (!response.ok) throw new Error(`Request failed with ${response.status}`);
  return response.json() as Promise<T>;
}

export const humanApprovalApi = {
  getQuestions: () => request<HumanQuestion[]>("/api/human-questions"),
  
  answerQuestion: (id: string, answer: string) => 
    request<HumanQuestion>(`/api/human-questions/${id}/answer`, { 
      method: "POST", 
      body: JSON.stringify({ answer }) 
    }),

  getApprovalRequests: (status?: string) => {
    const path = status ? `/api/approval-requests?status=${status}` : "/api/approval-requests";
    return request<ApprovalRequest[]>(path);
  },

  approveRequest: (id: string, reason: string) => 
    request<ApprovalRequest>(`/api/approval-requests/${id}/approve`, { 
      method: "POST", 
      body: JSON.stringify({ reason }) 
    }),

  rejectRequest: (id: string, reason: string) => 
    request<ApprovalRequest>(`/api/approval-requests/${id}/reject`, { 
      method: "POST", 
      body: JSON.stringify({ reason }) 
    }),
};
