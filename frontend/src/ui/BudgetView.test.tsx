import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { BudgetView } from "./BudgetView";

const organization = { id: "org-1", name: "10 KK AI Company", mission: "Build" };
const department = { id: "dep-1", organization_id: "org-1", name: "QA", mission: "Quality", description: "" };
const team = { id: "team-1", department_id: "dep-1", name: "Browser QA", objective: "Test", team_type: "qa" };
const agent = {
  id: "agent-1",
  team_id: "team-1",
  role_id: "role-1",
  model_id: "model-1",
  name: "QA Manager",
  initial_prompt: "",
  status: "active",
  role_name: "QA Manager",
  model_name: "gpt-4.1-mini"
};
const budget = { id: "budget-1", organization_id: "org-1", weekly_token_limit: 5000000, emergency_reserve_tokens: 250000 };
const period = { id: "period-1", company_budget_id: "budget-1", label: "weekly", token_limit: 5000000, used_tokens: 150, status: "active" };
const allocation = { id: "alloc-1", budget_period_id: "period-1", scope_type: "agent", scope_id: "agent-1", token_limit: 1000, used_tokens: 150, is_paused: false };
const dashboard = {
  organization_id: "org-1",
  weekly_token_limit: 5000000,
  used_tokens: 150,
  remaining_tokens: 4999850,
  usage_percent: 0,
  usage_by_department: { "dep-1": 150 },
  usage_by_team: { "team-1": 150 },
  usage_by_agent: { "agent-1": 150 }
};

function jsonResponse(payload: unknown, status = 200) {
  return Promise.resolve(new Response(JSON.stringify(payload), { status, headers: { "Content-Type": "application/json" } }));
}

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (init?.method === "POST" && url.endsWith("/api/budget/company-budgets")) return jsonResponse(budget, 201);
      if (init?.method === "POST" && url.endsWith("/api/budget/allocations")) return jsonResponse(allocation, 201);
      if (init?.method === "POST" && url.endsWith("/api/budget/token-usage-events")) return jsonResponse({}, 201);
      if (init?.method === "POST" && url.endsWith("/api/budget/decisions")) return jsonResponse({}, 201);
      if (url.endsWith("/api/organizations")) return jsonResponse([organization]);
      if (url.endsWith("/api/departments")) return jsonResponse([department]);
      if (url.endsWith("/api/teams")) return jsonResponse([team]);
      if (url.endsWith("/api/agents")) return jsonResponse([agent]);
      if (url.endsWith("/api/budget/company-budgets")) return jsonResponse([budget]);
      if (url.endsWith("/api/budget/periods")) return jsonResponse([period]);
      if (url.endsWith("/api/budget/allocations")) return jsonResponse([allocation]);
      if (url.endsWith("/api/budget/dashboard/org-1")) return jsonResponse(dashboard);
      return jsonResponse([]);
    })
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("Budget View", () => {
  it("test_budget_dashboard_renders", async () => {
    render(<BudgetView />);

    expect(await screen.findByRole("heading", { name: "Budget" })).toBeInTheDocument();
    expect(await screen.findByText("5,000,000")).toBeInTheDocument();
  });

  it("test_budget_usage_by_department", async () => {
    render(<BudgetView />);

    expect(await screen.findByText("QA Manager: 150")).toBeInTheDocument();
  });

  it("test_budget_usage_by_agent", async () => {
    render(<BudgetView />);

    expect(await screen.findByLabelText("Budget dashboard")).toHaveTextContent("QA Manager");
  });

  it("test_budget_alert_card", async () => {
    const user = userEvent.setup();
    render(<BudgetView />);

    await user.click(await screen.findByRole("button", { name: "Pause" }));

    await waitFor(() =>
      expect(vi.mocked(fetch).mock.calls.some(([url, init]) => String(url).endsWith("/api/budget/decisions") && (init as RequestInit)?.method === "POST")).toBe(true)
    );
  });
});
