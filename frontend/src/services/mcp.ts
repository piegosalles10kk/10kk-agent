const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export interface MCPServer {
  id: string;
  name: string;
  command: string;
  args: string[];
  env: Record<string, string>;
  is_active: boolean;
  created_at: string;
}

export interface PatchRequest {
  id: string;
  agent_run_id: string;
  file_path: string;
  diff_content: string;
  status: 'pending' | 'approved' | 'applied' | 'rejected';
  created_at: string;
  decided_at: string | null;
}

export interface FileOperationLog {
  id: string;
  op: string;
  path: string;
  time: string;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init
  });
  if (!response.ok) throw new Error(`Request failed with ${response.status}`);
  return response.json() as Promise<T>;
}

export const mcpApi = {
  getServers: () => request<MCPServer[]>("/api/mcp/servers"),
  createServer: (payload: Partial<MCPServer>) => 
    request<MCPServer>("/api/mcp/servers", { method: "POST", body: JSON.stringify(payload) }),
  getPatches: (status?: string) => {
    const path = status ? `/api/mcp/patches?status=${status}` : "/api/mcp/patches";
    return request<PatchRequest[]>(path);
  },
  reviewPatch: (id: string, decision: 'approved' | 'rejected', comment?: string) => 
    request<PatchRequest>(`/api/mcp/patches/${id}/review`, { 
      method: "POST", 
      body: JSON.stringify({ decision, comment }) 
    }),
  getFileLogs: () => request<FileOperationLog[]>("/api/mcp/file-logs"),
};
