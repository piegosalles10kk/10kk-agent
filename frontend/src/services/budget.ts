import type { Agent, Department, Organization, Team } from "./organization";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export type CompanyBudget = {
  id: string;
  organization_id: string;
  weekly_token_limit: number;
  emergency_reserve_tokens: number;
};

export type BudgetPeriod = {
  id: string;
  company_budget_id: string;
  label: string;
  token_limit: number;
  used_tokens: number;
  status: string;
};

export type BudgetAllocation = {
  id: string;
  budget_period_id: string;
  scope_type: string;
  scope_id: string;
  token_limit: number;
  used_tokens: number;
  is_paused: boolean;
};

export type BudgetDashboard = {
  organization_id: string;
  weekly_token_limit: number;
  used_tokens: number;
  remaining_tokens: number;
  usage_percent: number;
  usage_by_department: Record<string, number>;
  usage_by_team: Record<string, number>;
  usage_by_agent: Record<string, number>;
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init
  });
  if (!response.ok) throw new Error(`Request failed with ${response.status}`);
  return response.json() as Promise<T>;
}

export const budgetApi = {
  organizations: () => request<Organization[]>("/api/organizations"),
  departments: () => request<Department[]>("/api/departments"),
  teams: () => request<Team[]>("/api/teams"),
  agents: () => request<Agent[]>("/api/agents"),
  budgets: () => request<CompanyBudget[]>("/api/budget/company-budgets"),
  periods: () => request<BudgetPeriod[]>("/api/budget/periods"),
  allocations: () => request<BudgetAllocation[]>("/api/budget/allocations"),
  createBudget: (payload: { organization_id: string; weekly_token_limit: number; emergency_reserve_tokens: number }) =>
    request<CompanyBudget>("/api/budget/company-budgets", { method: "POST", body: JSON.stringify(payload) }),
  createAllocation: (payload: { budget_period_id: string; scope_type: string; scope_id: string; token_limit: number }) =>
    request<BudgetAllocation>("/api/budget/allocations", { method: "POST", body: JSON.stringify(payload) }),
  createUsage: (payload: { organization_id: string; agent_id: string; input_tokens: number; output_tokens: number; reason: string }) =>
    request("/api/budget/token-usage-events", { method: "POST", body: JSON.stringify(payload) }),
  createDecision: (payload: { organization_id: string; action: string; reason: string; expected_savings_tokens: number }) =>
    request("/api/budget/decisions", { method: "POST", body: JSON.stringify(payload) }),
  dashboard: (organizationId: string) => request<BudgetDashboard>(`/api/budget/dashboard/${organizationId}`)
};
