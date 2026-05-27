const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export interface AuditLog {
  id: string;
  actor_id: string;
  actor_type: string;
  action: string;
  resource_type: string;
  resource_id: string | null;
  status: string;
  payload_json: any;
  ip_address: string | null;
  created_at: string;
}

export interface GlobalPolicy {
  id: string;
  name: string;
  description: string | null;
  scope: string;
  rule_definition: any;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init
  });
  if (!response.ok) throw new Error(`Request failed with ${response.status}`);
  return response.json() as Promise<T>;
}

export const governanceApi = {
  getAuditLogs: (actorId?: string) => {
    const path = actorId ? `/api/observability/audit?actor_id=${actorId}` : "/api/observability/audit";
    return request<AuditLog[]>(path);
  },
  getPolicies: () => request<GlobalPolicy[]>("/api/policies"),
  createPolicy: (payload: Partial<GlobalPolicy>) => 
    request<GlobalPolicy>("/api/policies", { method: "POST", body: JSON.stringify(payload) }),
  togglePolicy: (id: string) => 
    request<GlobalPolicy>(`/api/policies/${id}/toggle`, { method: "PATCH" }),
};
