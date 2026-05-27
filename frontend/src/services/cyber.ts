const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export interface CyberIncident {
  id: string;
  title: string;
  description: string | null;
  severity: 'low' | 'medium' | 'high' | 'critical';
  status: 'open' | 'investigating' | 'mitigated' | 'resolved' | 'false_positive';
  source: string;
  affected_asset: string | null;
  created_at: string;
  resolved_at: string | null;
}

export interface VulnerabilityReport {
  id: string;
  agent_id: string | null;
  target_type: string;
  target_name: string;
  vulnerability_details: Record<string, unknown>;
  remediation_steps: string | null;
  risk_score: number;
  created_at: string;
}

export interface SecurityPolicy {
  id: string;
  name: string;
  rule_type: string;
  config_json: Record<string, unknown>;
  is_active: boolean;
  created_at: string;
}

export interface SecurityScope {
  id: string;
  name: string;
  description: string | null;
  is_active: boolean;
  created_at: string;
}

export interface AuthorizedTarget {
  id: string;
  scope_id: string;
  target_type: string;
  target_value: string;
  notes: string | null;
  is_active: boolean;
  created_at: string;
}

export interface ScannerConfig {
  id: string;
  name: string;
  scanner_type: 'zap' | 'openvas';
  base_url: string;
  is_active: boolean;
  created_at: string;
}

export interface ScanJob {
  id: string;
  scanner_config_id: string;
  red_team_run_id: string | null;
  target_id: string;
  target_url: string;
  status: 'pending' | 'running' | 'completed' | 'failed';
  findings_count: number;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
}

export interface SecurityAlert {
  id: string;
  source: string;
  name: string;
  risk: string;
  confidence: string;
  description: string;
  url: string;
  solution: string;
  cwe: number | null;
  evidence: string | null;
  created_at: string;
}

export interface SecurityFinding {
  id: string;
  red_team_run_id: string | null;
  blue_team_run_id: string | null;
  severity: 'critical' | 'high' | 'medium' | 'low' | 'info';
  title: string;
  description: string | null;
  affected_target: string | null;
  cve_id: string | null;
  auto_incident_created: boolean;
  incident_id: string | null;
  created_at: string;
}

export interface RiskReport {
  id: string;
  total_findings: number;
  critical_count: number;
  high_count: number;
  medium_count: number;
  low_count: number;
  risk_score: number;
  recommendations: string[];
  generated_at: string;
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

export const cyberApi = {
  // Incidents
  getIncidents: (status?: string) => {
    const path = status ? `/api/cyber/incidents?status=${status}` : "/api/cyber/incidents";
    return request<CyberIncident[]>(path);
  },
  createIncident: (payload: { title: string; description?: string; severity: string; source: string; affected_asset?: string }) =>
    request<CyberIncident>("/api/cyber/incidents", { method: "POST", body: JSON.stringify(payload) }),
  updateIncidentStatus: (id: string, status: string) =>
    request<CyberIncident>(`/api/cyber/incidents/${id}/status?status=${status}`, { method: "PATCH" }),

  // Vulnerabilities
  getVulnerabilities: () => request<VulnerabilityReport[]>("/api/cyber/vulnerabilities"),
  createVulnerability: (payload: { target_type: string; target_name: string; risk_score?: number }) =>
    request<VulnerabilityReport>("/api/cyber/vulnerabilities", { method: "POST", body: JSON.stringify(payload) }),

  // Policies
  getPolicies: () => request<SecurityPolicy[]>("/api/cyber/policies"),
  createPolicy: (payload: { name: string; rule_type: string; config_json?: Record<string, unknown> }) =>
    request<SecurityPolicy>("/api/cyber/policies", { method: "POST", body: JSON.stringify(payload) }),
  togglePolicy: (id: string) =>
    request<SecurityPolicy>(`/api/cyber/policies/${id}/toggle`, { method: "PATCH" }),

  // Scopes & Targets
  getScopes: () => request<SecurityScope[]>("/api/cyber/scopes"),
  createScope: (payload: { name: string; description?: string }) =>
    request<SecurityScope>("/api/cyber/scopes", { method: "POST", body: JSON.stringify(payload) }),
  getTargets: (scopeId: string) => request<AuthorizedTarget[]>(`/api/cyber/scopes/${scopeId}/targets`),
  addTarget: (scopeId: string, payload: { target_type: string; target_value: string; notes?: string }) =>
    request<AuthorizedTarget>(`/api/cyber/scopes/${scopeId}/targets`, { method: "POST", body: JSON.stringify(payload) }),

  // Scanner Config
  getScanners: () => request<ScannerConfig[]>("/api/cyber/scanners"),
  createScanner: (payload: { name: string; scanner_type: string; base_url: string; api_key?: string }) =>
    request<ScannerConfig>("/api/cyber/scanners", { method: "POST", body: JSON.stringify(payload) }),
  testScanner: (scannerId: string) =>
    request<{ ok: boolean; detail: string }>(`/api/cyber/scanners/${scannerId}/test`, { method: "POST" }),
  deleteScanner: (scannerId: string) =>
    fetch(`${API_BASE_URL}/api/cyber/scanners/${scannerId}`, { method: "DELETE" }),

  // Scan Jobs
  getScans: () => request<ScanJob[]>("/api/cyber/scans"),
  startScan: (scannerId: string, targetUrl: string) =>
    request<ScanJob>(`/api/cyber/scanners/${scannerId}/scan`, {
      method: "POST",
      body: JSON.stringify({ target_url: targetUrl })
    }),
  getScan: (scanId: string) => request<ScanJob>(`/api/cyber/scans/${scanId}`),

  // Findings & Alerts
  getFindings: (severity?: string) => {
    const path = severity ? `/api/cyber/findings?severity=${severity}` : "/api/cyber/findings";
    return request<SecurityFinding[]>(path);
  },
  getAlerts: () => request<SecurityAlert[]>("/api/cyber/alerts"),

  // Mitigations
  getMitigations: (findingId: string) =>
    request<Array<{ id: string; title: string; status: string }>>(`/api/cyber/findings/${findingId}/mitigations`),
  createMitigation: (findingId: string, payload: { title: string; description?: string; assignee_agent_id?: string }) =>
    request<{ id: string; title: string; status: string }>(`/api/cyber/findings/${findingId}/mitigations`, {
      method: "POST", body: JSON.stringify(payload)
    }),
  resolveMitigation: (taskId: string) =>
    request<{ id: string; status: string }>(`/api/cyber/mitigations/${taskId}/resolve`, { method: "PATCH" }),

  // Risk Reports
  getRiskReports: () => request<RiskReport[]>("/api/cyber/risk-reports"),
  generateRiskReport: () => request<RiskReport>("/api/cyber/risk-reports/generate", { method: "POST" }),
};
