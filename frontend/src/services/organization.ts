import type { LLMModel } from "./llmSettings";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export type Organization = { id: string; name: string; mission: string };
export type Department = {
  id: string;
  organization_id: string;
  name: string;
  mission: string;
  description: string;
};
export type Team = {
  id: string;
  department_id: string;
  name: string;
  objective: string;
  team_type: string;
};
export type Role = { id: string; organization_id: string; name: string; description: string };
export type Agent = {
  id: string;
  team_id: string;
  role_id: string;
  model_id: string | null;
  name: string;
  initial_prompt: string;
  status: string;
  role_name: string;
  model_name: string;
};

export type OrganizationTree = {
  organization: Organization;
  departments: Array<{
    id: string;
    name: string;
    mission: string;
    teams: Array<{
      id: string;
      name: string;
      team_type: string;
      agents: Array<{ id: string; name: string; role: string; status: string }>;
    }>;
  }>;
  supervisor_edges: Array<{ id: string; supervisor_agent_id: string; subordinate_agent_id: string }>;
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init
  });
  if (!response.ok) {
    throw new Error(`Request failed with ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export const organizationApi = {
  organizations: () => request<Organization[]>("/api/organizations"),
  departments: () => request<Department[]>("/api/departments"),
  teams: () => request<Team[]>("/api/teams"),
  roles: () => request<Role[]>("/api/roles"),
  agents: () => request<Agent[]>("/api/agents"),
  models: () => request<LLMModel[]>("/api/settings/llm/models"),
  tree: (organizationId: string) => request<OrganizationTree>(`/api/organizations/${organizationId}/tree`),
  createOrganization: (payload: { name: string; mission: string }) =>
    request<Organization>("/api/organizations", { method: "POST", body: JSON.stringify(payload) }),
  createDepartment: (payload: {
    organization_id: string;
    name: string;
    mission: string;
    description: string;
  }) => request<Department>("/api/departments", { method: "POST", body: JSON.stringify(payload) }),
  createTeam: (payload: { department_id: string; name: string; objective: string; team_type: string }) =>
    request<Team>("/api/teams", { method: "POST", body: JSON.stringify(payload) }),
  createRole: (payload: { organization_id: string; name: string; description: string }) =>
    request<Role>("/api/roles", { method: "POST", body: JSON.stringify(payload) }),
  createAgent: (payload: {
    team_id: string;
    role_id: string;
    model_id: string;
    name: string;
    initial_prompt: string;
  }) => request<Agent>("/api/agents", { method: "POST", body: JSON.stringify(payload) }),
  updateAgentModel: (agentId: string, modelId: string | null) =>
    request<Agent>(`/api/agents/${agentId}/model`, {
      method: "PATCH",
      body: JSON.stringify({ model_id: modelId })
    }),
  createSupervisorEdge: (payload: { supervisor_agent_id: string; subordinate_agent_id: string }) =>
    request("/api/agents/supervisor-edges", { method: "POST", body: JSON.stringify(payload) })
};
