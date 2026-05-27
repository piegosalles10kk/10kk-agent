import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { CanvasView } from "./CanvasView";

const organization = { id: "org-1", name: "10 KK AI Company", mission: "Build" };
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
const graph = { id: "graph-1", name: "QA smoke workflow", organization_id: "org-1" };
const version = { id: "version-1", graph_id: "graph-1", version: 1, snapshot: { nodes: [], edges: [] } };
const run = { id: "run-1", graph_version_id: "version-1", status: "completed", result: "Agent node completed" };
const detail = {
  ...run,
  agent_runs: [{ id: "agent-run-1", workflow_run_id: "run-1", agent_id: "agent-1", status: "completed", input: "Run workflow task", output: "Agent node completed" }],
  tool_calls: [{ id: "tool-1", workflow_run_id: "run-1", agent_run_id: "agent-run-1", tool_name: "mock_runtime", status: "completed", input: {}, output: { ok: true } }],
  execution_events: [
    { id: "event-1", workflow_run_id: "run-1", agent_run_id: null, event_type: "workflow_started", message: "Workflow started" },
    { id: "event-2", workflow_run_id: "run-1", agent_run_id: "agent-run-1", event_type: "agent_completed", message: "AgentRun completed" },
    { id: "event-3", workflow_run_id: "run-1", agent_run_id: null, event_type: "workflow_completed", message: "Workflow completed" }
  ]
};

function jsonResponse(payload: unknown, status = 200) {
  return Promise.resolve(new Response(JSON.stringify(payload), { status, headers: { "Content-Type": "application/json" } }));
}

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (init?.method === "POST" && url.endsWith("/api/graphs")) return jsonResponse(graph, 201);
      if (init?.method === "POST" && url.endsWith("/api/graphs/graph-1/versions")) return jsonResponse(version, 201);
      if (init?.method === "POST" && url.endsWith("/api/workflow-runs")) return jsonResponse(run, 201);
      if (url.endsWith("/api/workflow-runs/run-1")) return jsonResponse(detail);
      if (url.endsWith("/api/organizations")) return jsonResponse([organization]);
      if (url.endsWith("/api/agents")) return jsonResponse([agent]);
      if (url.endsWith("/api/graphs")) return jsonResponse([graph]);
      return jsonResponse([]);
    })
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("Canvas View", () => {
  it("test_canvas_renders", async () => {
    render(<CanvasView />);

    expect(await screen.findByText("Workflow Designer")).toBeInTheDocument();
    expect(await screen.findByLabelText("Workflow canvas")).toBeInTheDocument();
  });

  it("test_agent_node_renders", async () => {
    render(<CanvasView />);

    expect(await screen.findByText("Agent: QA Manager")).toBeInTheDocument();
  });

  it("test_save_graph_button", async () => {
    const user = userEvent.setup();
    render(<CanvasView />);

    await user.click(await screen.findByRole("button", { name: "Save Graph" }));

    await waitFor(() =>
      expect(vi.mocked(fetch).mock.calls.some(([url, init]) => String(url).endsWith("/api/graphs") && (init as RequestInit)?.method === "POST")).toBe(true)
    );
  });

  it("test_run_workflow_button", async () => {
    const user = userEvent.setup();
    render(<CanvasView />);

    await user.click(await screen.findByRole("button", { name: "Save Graph" }));
    await user.click(await screen.findByRole("button", { name: "Executar Workflow" }));

    expect(await screen.findByText(/Workflow completed/)).toBeInTheDocument();
  });
});
