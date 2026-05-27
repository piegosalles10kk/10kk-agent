import { cleanup, render, screen, waitForElementToBeRemoved } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import RemoteOpsView from "./RemoteOpsView";

describe("RemoteOpsView", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  const mockApi = {
    getHosts: async () => [{
      id: "host-1",
      name: "Production VPS",
      host: "1.2.3.4",
      port: 22,
      username: "root",
      is_active: true,
      created_at: new Date().toISOString()
    }],
    getRuns: async () => [{
      id: "run-1",
      host_id: "host-1",
      command: "uptime",
      status: "completed",
      exit_code: 0,
      stdout: "up 10 days",
      stderr: null,
      started_at: new Date().toISOString(),
      finished_at: new Date().toISOString()
    }],
    createHost: async () => ({}),
    runCommand: async () => ({}),
  };

  it("renders the host list and selected host details", async () => {
    render(<RemoteOpsView api={mockApi as any} />);
    
    await waitForElementToBeRemoved(() => screen.queryByTestId("loading-spinner"));
    
    expect(screen.getByText("Production VPS")).toBeInTheDocument();
  });

  it("shows the recent activity (command runs)", async () => {
    render(<RemoteOpsView api={mockApi as any} />);
    
    await waitForElementToBeRemoved(() => screen.queryByTestId("loading-spinner"));
    
    expect(screen.getByText("uptime")).toBeInTheDocument();
  });
});
