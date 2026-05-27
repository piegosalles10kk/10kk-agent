const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export interface IncidentComment {
  id: string;
  incident_id: string;
  author_name: string;
  author_type: 'human' | 'agent' | 'system';
  content: string;
  created_at: string;
}

export interface IncidentEvidence {
  id: string;
  incident_id: string;
  submitted_by: string;
  evidence_type: 'log' | 'text' | 'api_response' | 'screenshot';
  title: string;
  content: string;
  created_at: string;
}

export interface Incident {
  id: string;
  title: string;
  description: string;
  status: 'open' | 'in_progress' | 'resolved' | 'closed';
  priority: 'p0' | 'p1' | 'p2' | 'p3';
  severity: 'critical' | 'high' | 'medium' | 'low';
  organization_id: string | null;
  workflow_run_id: string | null;
  assigned_department_id: string | null;
  assigned_team_id: string | null;
  assigned_agent_id: string | null;
  requester_name: string | null;
  source: string;
  created_at: string;
  resolved_at: string | null;
  comments: IncidentComment[];
  evidence: IncidentEvidence[];
}

export interface ChangeRequest {
  id: string;
  title: string;
  description: string;
  status: 'draft' | 'pending_approval' | 'approved' | 'implemented' | 'rejected' | 'rolled_back';
  risk_level: 'low' | 'medium' | 'high' | 'critical';
  organization_id: string | null;
  implementation_notes: string;
  scheduled_at: string | null;
  implemented_at: string | null;
  created_at: string;
}

export interface ITILDashboard {
  incidents_open: number;
  changes_pending: number;
  service_requests_open: number;
  runbooks_active: number;
  problems_open: number;
  sla_policies_active: number;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init
  });
  if (!response.ok) throw new Error(`Request failed with ${response.status}`);
  return response.json() as Promise<T>;
}

export const itilApi = {
  getDashboard: () => request<ITILDashboard>("/api/itil/dashboard"),

  getIncidents: (status?: string) => {
    const path = status ? `/api/itil/incidents?status=${status}` : "/api/itil/incidents";
    return request<Incident[]>(path);
  },

  getIncident: (id: string) => request<Incident>(`/api/itil/incidents/${id}`),

  createIncident: (data: { title: string; description?: string; priority?: string; severity?: string; source?: string }) =>
    request<Incident>("/api/itil/incidents", { method: "POST", body: JSON.stringify(data) }),

  updateIncident: (id: string, data: Partial<{ title: string; description: string; status: string; priority: string; severity: string }>) =>
    request<Incident>(`/api/itil/incidents/${id}`, { method: "PATCH", body: JSON.stringify(data) }),

  resolveIncident: (id: string) => request<Incident>(`/api/itil/incidents/${id}/resolve`, { method: "POST" }),

  assignIncident: (id: string, data: { assigned_department_id?: string; assigned_team_id?: string; assigned_agent_id?: string }) =>
    request<Incident>(`/api/itil/incidents/${id}/assign`, { method: "POST", body: JSON.stringify(data) }),

  getComments: (id: string) => request<IncidentComment[]>(`/api/itil/incidents/${id}/comments`),

  addComment: (id: string, data: { content: string; author_name?: string; author_type?: string }) =>
    request<IncidentComment>(`/api/itil/incidents/${id}/comments`, { method: "POST", body: JSON.stringify(data) }),

  getEvidence: (id: string) => request<IncidentEvidence[]>(`/api/itil/incidents/${id}/evidence`),

  addEvidence: (id: string, data: { title: string; content: string; evidence_type?: string; submitted_by?: string }) =>
    request<IncidentEvidence>(`/api/itil/incidents/${id}/evidence`, { method: "POST", body: JSON.stringify(data) }),

  getChangeRequests: () => request<ChangeRequest[]>("/api/itil/change-requests"),

  approveChangeRequest: (id: string) => request<ChangeRequest>(`/api/itil/change-requests/${id}/approve`, { method: "POST" }),

  implementChangeRequest: (id: string) => request<ChangeRequest>(`/api/itil/change-requests/${id}/implement`, { method: "POST" }),
};
