import { cleanup, render, screen, waitForElementToBeRemoved } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import BIPanelView from "./BIPanelView";

describe("BIPanelView", () => {
  afterEach(() => {
    cleanup();
  });

  const mockApi = {
    getForecasts: async () => [{
      id: "for-1",
      target_period_start: new Date().toISOString(),
      estimated_tokens: 12400000,
      confidence_score: 0.94,
      growth_factor: 1.4,
      created_at: new Date().toISOString()
    }],
    getInsights: async () => [{
      id: "ins-1",
      type: "efficiency",
      title: "Optimization Insight",
      content: "Found pattern in token usage.",
      recommended_action: "Action Name",
      is_dismissed: false,
      created_at: new Date().toISOString()
    }]
  };

  it("renders the BI dashboard with forecast data", async () => {
    render(<BIPanelView api={mockApi as any} />);
    
    await waitForElementToBeRemoved(() => screen.queryByTestId("loading-spinner"));
    
    expect(screen.getByText("AI Business Intelligence")).toBeInTheDocument();
    expect(screen.getByText("94% Confidence")).toBeInTheDocument();
  });

  it("shows strategic insights cards", async () => {
    render(<BIPanelView api={mockApi as any} />);
    
    await waitForElementToBeRemoved(() => screen.queryByTestId("loading-spinner"));
    
    expect(screen.getByText("Optimization Insight")).toBeInTheDocument();
    expect(screen.getByText("Action Name")).toBeInTheDocument();
  });
});
