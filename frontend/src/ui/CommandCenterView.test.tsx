import { cleanup, render, screen, waitForElementToBeRemoved } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import CommandCenterView from "./CommandCenterView";

describe("CommandCenterView", () => {
  afterEach(() => {
    cleanup();
  });

  const mockApi = {
    getSystemMetrics: async () => [{
      id: "met-1",
      name: "cpu_usage",
      value: 25.5,
      unit: "%",
      timestamp: new Date().toISOString()
    }],
    getAgentMetrics: async () => [{
      id: "aget-1",
      agent_id: "agent-1",
      tasks_completed: 10,
      tokens_used: 5000,
      success_rate: 0.98,
      period_start: new Date().toISOString(),
      period_end: new Date().toISOString()
    }]
  };

  it("renders the command center dashboard", async () => {
    render(<CommandCenterView api={mockApi as any} />);
    
    await waitForElementToBeRemoved(() => screen.queryByTestId("loading-spinner"));
    
    expect(screen.getByText("Command Center v2.0")).toBeInTheDocument();
    expect(screen.getByText("OPERATIONAL")).toBeInTheDocument();
  });

  it("shows system metrics data", async () => {
    render(<CommandCenterView api={mockApi as any} />);
    
    await waitForElementToBeRemoved(() => screen.queryByTestId("loading-spinner"));
    
    expect(screen.getByText("CPU Load")).toBeInTheDocument();
    expect(screen.getByText("Token Burn")).toBeInTheDocument();
  });
});
