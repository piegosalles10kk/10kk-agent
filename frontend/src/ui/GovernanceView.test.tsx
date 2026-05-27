import { cleanup, render, screen, waitForElementToBeRemoved } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import GovernanceView from "./GovernanceView";

describe("GovernanceView", () => {
  afterEach(() => {
    cleanup();
  });

  const mockApi = {
    getAuditLogs: async () => [{
      id: "log-1",
      actor_id: "agent-1",
      actor_type: "agent",
      action: "CREATE_FILE",
      resource_type: "file",
      resource_id: "file-1",
      status: "success",
      payload_json: {},
      ip_address: "127.0.0.1",
      created_at: new Date().toISOString()
    }],
    getPolicies: async () => [{
      id: "pol-1",
      name: "Security Policy",
      description: "Require approval for deletions",
      scope: "system",
      rule_definition: {},
      is_active: true,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString()
    }],
    createPolicy: async () => ({}),
    togglePolicy: async () => ({})
  };

  it("renders the audit logs correctly", async () => {
    render(<GovernanceView api={mockApi as any} />);
    
    await waitForElementToBeRemoved(() => screen.queryByTestId("loading-spinner"));
    
    expect(screen.getByText("CREATE FILE")).toBeInTheDocument();
    expect(screen.getByText("agent:agent-1")).toBeInTheDocument();
  });

  it("renders the policies when tab is switched", async () => {
    render(<GovernanceView api={mockApi as any} />);
    
    await waitForElementToBeRemoved(() => screen.queryByTestId("loading-spinner"));
    
    // Switch to policies tab
    const policyTab = screen.getByText("Policy Engine");
    policyTab.click();
    
    expect(await screen.findByText("Security Policy")).toBeInTheDocument();
  });
});
