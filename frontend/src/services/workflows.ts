import type { Agent, Organization } from "./organization";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export type Graph = { id: string; name: string; organization_id: string; created_at?: string; updated_at?: string | null };
export type GraphVersion = { id: string; graph_id: string; version: number; snapshot: { nodes: unknown[]; edges: unknown[] } };
export type WorkflowRun = { id: string; graph_version_id: string; status: string; result: string };
export type WorkflowRunDetail = WorkflowRun & {
  agent_runs: Array<{ id: string; agent_id: string | null; status: string; input: string; output: string }>;
  tool_calls: Array<{ id: string; tool_name: string; status: string }>;
  execution_events: Array<{ id: string; event_type: string; message: string }>;
};

export interface GraphValidationResult {
  valid: boolean;
  errors: string[];
  warnings: string[];
}

export interface CanvasNodeChange {
  op: 'add' | 'update' | 'delete';
  node_id: string;
  data?: Record<string, unknown>;
  position?: { x: number; y: number };
  type?: string;
}

export interface CanvasEdgeChange {
  op: 'add' | 'update' | 'delete';
  edge_id: string;
  source?: string;
  target?: string;
  condition?: Record<string, unknown>;
  label?: string;
}

export interface CanvasSyncPayload {
  version_token?: string;
  nodes: CanvasNodeChange[];
  edges: CanvasEdgeChange[];
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init
  });
  if (!response.ok) throw new Error(`Request failed with ${response.status}`);
  return response.json() as Promise<T>;
}

export const workflowApi = {
  organizations: () => request<Organization[]>("/api/organizations"),
  agents: () => request<Agent[]>("/api/agents"),
  graphs: () => request<Graph[]>("/api/graphs"),
  latestVersion: (graphId: string) => request<GraphVersion>(`/api/graphs/${graphId}/versions/latest`),
  listVersions: (graphId: string) => request<GraphVersion[]>(`/api/graphs/${graphId}/versions`),
  createGraph: (payload: { name: string; organization_id: string }) =>
    request<Graph>("/api/graphs", { method: "POST", body: JSON.stringify(payload) }),
  updateGraph: (graphId: string, payload: { name?: string }) =>
    request<Graph>(`/api/graphs/${graphId}`, { method: "PATCH", body: JSON.stringify(payload) }),
  validateGraph: (graphId: string) =>
    request<GraphValidationResult>(`/api/graphs/${graphId}/validate`, { method: "POST" }),
  createVersion: (graphId: string, snapshot: { nodes: unknown[]; edges: unknown[] }) =>
    request<GraphVersion>(`/api/graphs/${graphId}/versions`, { method: "POST", body: JSON.stringify({ snapshot }) }),
  runWorkflow: (graph_version_id: string, start_node_id?: string) =>
    request<WorkflowRun>("/api/workflow-runs", {
      method: "POST",
      body: JSON.stringify({ graph_version_id, start_node_id: start_node_id || null })
    }),
  executeNode: (runId: string, nodeId: string) =>
    request<WorkflowRun>(`/api/workflow-runs/${runId}/execute-node/${nodeId}`, { method: "POST" }),
  cancelWorkflow: (runId: string) =>
    request<WorkflowRun>(`/api/workflow-runs/${runId}/cancel`, { method: "POST" }),
  runDetail: (runId: string) => request<WorkflowRunDetail>(`/api/workflow-runs/${runId}`),
  syncCanvas: (graphId: string, payload: CanvasSyncPayload) =>
    request<GraphVersion>(`/api/graphs/${graphId}/sync`, {
      method: "POST",
      body: JSON.stringify(payload)
    }),
};
