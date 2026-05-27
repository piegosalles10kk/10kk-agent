const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export interface RemoteHost {
  id: string;
  name: string;
  host: string;
  port: number;
  username: string;
  ssh_key_path: string | null;
  project_id: string | null;
  credential_id: string | null;
  is_active: boolean;
  created_at: string;
}

export interface CommandRun {
  id: string;
  host_id: string;
  agent_run_id: string | null;
  command: string;
  status: 'pending' | 'running' | 'completed' | 'failed' | 'timeout';
  exit_code: number | null;
  stdout: string | null;
  stderr: string | null;
  started_at: string;
  finished_at: string | null;
}

export interface SSHCredential {
  id: string;
  name: string;
  auth_type: 'key' | 'password';
  username: string;
  private_key?: string;
  password?: string;
  created_at: string;
}

export interface SessionRecord {
  id: string;
  host_id: string;
  command: string;
  stdout: string | null;
  stderr: string | null;
  exit_code: number | null;
  session_type: 'command' | 'terminal';
  started_at: string;
  finished_at: string | null;
}

export interface SSHHostSummary {
  host_id: string;
  name: string;
  host: string;
  port: number;
  is_active: boolean;
  connection_ok: boolean;
  connection_detail: string;
}

export interface ConnectionTestResult {
  ok: boolean;
  detail: string;
  stdout: string | null;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init
  });
  if (!response.ok) throw new Error(`Request failed with ${response.status}`);
  return response.json() as Promise<T>;
}

export const remoteOpsApi = {
  getHosts: (projectId?: string) => {
    const path = projectId ? `/api/remote-ops/hosts?project_id=${projectId}` : "/api/remote-ops/hosts";
    return request<RemoteHost[]>(path);
  },
  getHost: (hostId: string) => request<RemoteHost>(`/api/remote-ops/hosts/${hostId}`),
  createHost: (payload: Partial<RemoteHost> & { name: string; host: string; username: string }) =>
    request<RemoteHost>("/api/remote-ops/hosts", { method: "POST", body: JSON.stringify(payload) }),
  testConnection: (hostId: string) =>
    request<ConnectionTestResult>(`/api/remote-ops/hosts/${hostId}/test`, { method: "POST" }),
  getHostStatus: (hostId: string) =>
    request<SSHHostSummary>(`/api/remote-ops/hosts/${hostId}/status`, { method: "POST" }),
  getRuns: (hostId?: string) => {
    const path = hostId ? `/api/remote-ops/runs?host_id=${hostId}` : "/api/remote-ops/runs";
    return request<CommandRun[]>(path);
  },
  runCommand: (hostId: string, command: string) =>
    request<CommandRun>("/api/remote-ops/run", {
      method: "POST",
      body: JSON.stringify({ host_id: hostId, command })
    }),
  getCredentials: () => request<SSHCredential[]>("/api/remote-ops/credentials"),
  createCredential: (payload: { name: string; auth_type: string; username: string; private_key?: string; password?: string }) =>
    request<SSHCredential>("/api/remote-ops/credentials", { method: "POST", body: JSON.stringify(payload) }),
  deleteCredential: (id: string) =>
    fetch(`${API_BASE_URL}/api/remote-ops/credentials/${id}`, { method: "DELETE" }),
  getAudit: (hostId?: string) => {
    const path = hostId ? `/api/remote-ops/audit?host_id=${hostId}` : "/api/remote-ops/audit";
    return request<SessionRecord[]>(path);
  },
};

export function createTerminalWebSocket(hostId: string): WebSocket {
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const host = window.location.hostname === "localhost"
    ? `${API_BASE_URL.replace("http://", "").replace("https://", "")}`
    : window.location.host;
  return new WebSocket(`${protocol}//${host}/api/remote-ops/ws/${hostId}`);
}
