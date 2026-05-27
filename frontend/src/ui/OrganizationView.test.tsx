import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { OrganizationView } from "./OrganizationView";

const organization = { id: "org-1", name: "10 KK AI Company", mission: "Build" };
const department = {
  id: "dep-1",
  organization_id: "org-1",
  name: "QA",
  mission: "Quality",
  description: "QA department"
};
const team = { id: "team-1", department_id: "dep-1", name: "Browser QA", objective: "Test", team_type: "qa" };
const role = { id: "role-1", organization_id: "org-1", name: "QA Manager", description: "Manage QA" };
const model = {
  id: "model-1",
  provider_id: "provider-1",
  provider_name: "OpenAI",
  model_name: "gpt-4.1-mini",
  display_name: "GPT-4.1 Mini",
  context_window: 128000,
  supports_json: true,
  is_enabled: true,
  is_available: true,
  is_default: true
};
const agent = {
  id: "agent-1",
  team_id: "team-1",
  role_id: "role-1",
  model_id: "model-1",
  name: "QA Manager",
  initial_prompt: "Manage QA",
  status: "active",
  role_name: "QA Manager",
  model_name: "gpt-4.1-mini"
};

function expectPost(path: string) {
  expect(
    vi
      .mocked(fetch)
      .mock.calls.some(([url, init]) => String(url).includes(path) && (init as RequestInit | undefined)?.method === "POST")
  ).toBe(true);
}

function jsonResponse(payload: unknown, status = 200) {
  return Promise.resolve(new Response(JSON.stringify(payload), { status, headers: { "Content-Type": "application/json" } }));
}

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (init?.method === "POST") {
        if (url.endsWith("/api/departments")) return jsonResponse(department, 201);
        if (url.endsWith("/api/teams")) return jsonResponse(team, 201);
        if (url.endsWith("/api/agents")) return jsonResponse(agent, 201);
        if (url.endsWith("/api/roles")) return jsonResponse(role, 201);
        if (url.endsWith("/api/organizations")) return jsonResponse(organization, 201);
      }
      if (url.endsWith("/api/organizations/org-1/tree")) {
        return jsonResponse({
          organization,
          departments: [{ ...department, teams: [{ ...team, agents: [{ ...agent, role: "QA Manager" }] }] }],
          supervisor_edges: []
        });
      }
      if (url.endsWith("/api/organizations")) return jsonResponse([organization]);
      if (url.endsWith("/api/departments")) return jsonResponse([department]);
      if (url.endsWith("/api/teams")) return jsonResponse([team]);
      if (url.endsWith("/api/roles")) return jsonResponse([role]);
      if (url.endsWith("/api/agents")) return jsonResponse([agent]);
      if (url.endsWith("/api/settings/llm/models")) return jsonResponse([model]);
      return jsonResponse({});
    })
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("Organization View", () => {
  it("test_organization_page_renders", async () => {
    render(<OrganizationView />);

    expect(await screen.findByRole("heading", { name: "Organization" })).toBeInTheDocument();
    expect((await screen.findAllByText("10 KK AI Company")).length).toBeGreaterThan(0);
  });

  it("test_create_department_modal", async () => {
    const user = userEvent.setup();
    render(<OrganizationView />);

    await screen.findByText("QA");
    await user.type(await screen.findByLabelText("Department name"), "QA");
    await user.click(screen.getByRole("button", { name: "Create Department" }));

    await waitFor(() => expectPost("/api/departments"));
  });

  it("test_create_team_modal", async () => {
    const user = userEvent.setup();
    render(<OrganizationView />);

    await screen.findAllByText("Browser QA");
    await user.type(await screen.findByLabelText("Team name"), "Browser QA");
    await user.click(screen.getByRole("button", { name: "Create Team" }));

    await waitFor(() => expectPost("/api/teams"));
  });

  it("test_create_agent_modal", async () => {
    const user = userEvent.setup();
    render(<OrganizationView />);

    await screen.findByText("OpenAI / GPT-4.1 Mini");
    await user.type(await screen.findByLabelText("Agent name"), "QA Manager");
    await user.click(screen.getByRole("button", { name: "Create Agent" }));

    await waitFor(() => expectPost("/api/agents"));
  });

  it("test_agent_card_shows_model_role_status", async () => {
    render(<OrganizationView />);

    expect(await screen.findByText("QA Manager / QA Manager")).toBeInTheDocument();
  });
});
