import { cleanup, render, screen, waitForElementToBeRemoved } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import CyberView from "./CyberView";

describe("CyberView", () => {
  afterEach(() => {
    cleanup();
  });

  const mockApi = {
    getIncidents: async () => [{
      id: "inc-1",
      title: "DDoS Attack",
      description: "Massive traffic from botnet",
      severity: "critical",
      status: "open",
      source: "SIEM",
      affected_asset: "Load Balancer",
      created_at: new Date().toISOString(),
      resolved_at: null
    }],
    getVulnerabilities: async () => [{
      id: "vul-1",
      agent_id: "agent-1",
      target_type: "code",
      target_name: "Auth Service",
      vulnerability_details: {},
      remediation_steps: "Update jwt-library",
      risk_score: 85,
      created_at: new Date().toISOString()
    }],
    getPolicies: async () => [{
      id: "pol-1",
      name: "Global Firewall",
      rule_type: "blocklist",
      config_json: {},
      is_active: true,
      created_at: new Date().toISOString()
    }],
    updateIncidentStatus: async () => ({})
  };

  it("renders the security dashboard with active incidents", async () => {
    render(<CyberView api={mockApi as any} />);
    
    await waitForElementToBeRemoved(() => screen.queryByTestId("loading-spinner"));
    
    expect(screen.getByText("DDoS Attack")).toBeInTheDocument();
    expect(screen.getByText("SIEM")).toBeInTheDocument();
  });

  it("renders the stats cards correctly", async () => {
    render(<CyberView api={mockApi as any} />);
    
    await waitForElementToBeRemoved(() => screen.queryByTestId("loading-spinner"));
    
    expect(screen.getByText("Active Incidents")).toBeInTheDocument();
    expect(screen.getByText("Vulnerabilities")).toBeInTheDocument();
  });
});
