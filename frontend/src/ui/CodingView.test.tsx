import { cleanup, render, screen, waitForElementToBeRemoved } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import CodingView from "./CodingView";

describe("CodingView", () => {
  afterEach(() => {
    cleanup();
  });

  const mockApi = {
    getProviders: async () => [{
      id: "prov-1",
      name: "Claude Code",
      provider_type: "claude_code",
      execution_mode: "local_cli",
      status: "active",
      is_active: true
    }],
    getRuns: async () => [{
      id: "run-1",
      agent_id: "agent-1",
      provider_id: "prov-1",
      status: "ready_for_review",
      task_prompt: "Fix login bug",
      started_at: new Date().toISOString(),
      finished_at: new Date().toISOString(),
      exit_code: 0
    }],
    createRun: async () => ({})
  };

  it("renders the coding agents view", async () => {
    render(<CodingView api={mockApi as any} />);
    
    await waitForElementToBeRemoved(() => screen.queryByTestId("loading-spinner"));
    
    expect(screen.getByText("Claude Code")).toBeInTheDocument();
    expect(screen.getByText(/DEVELOPER OPERATIONS/i)).toBeInTheDocument();
  });

  it("switches to runs tab and shows task", async () => {
    render(<CodingView api={mockApi as any} />);
    
    await waitForElementToBeRemoved(() => screen.queryByTestId("loading-spinner"));
    
    const runsTab = screen.getByText("runs");
    runsTab.click();
    
    expect(await screen.findByText("Fix login bug")).toBeInTheDocument();
  });
});
