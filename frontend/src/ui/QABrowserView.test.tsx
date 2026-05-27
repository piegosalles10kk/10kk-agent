import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import QABrowserView from "./QABrowserView";

describe("QABrowserView", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  const mockApi = {
    getPlans: vi.fn().mockResolvedValue([{
      id: "plan-1",
      name: "Smoke Test",
      target_url: "http://example.com",
      steps_json: [],
      created_at: new Date().toISOString()
    }]),
    getRuns: vi.fn().mockResolvedValue([{
      id: "run-1",
      plan_id: "plan-1",
      status: "passed",
      started_at: new Date().toISOString(),
      finished_at: new Date().toISOString(),
      summary: "All passed"
    }]),
    getArtifacts: vi.fn().mockResolvedValue([]),
    triggerRun: vi.fn().mockResolvedValue({}),
    createPlan: vi.fn(),
  };

  it("renders the test plans and selected plan details", async () => {
    render(<QABrowserView api={mockApi as any} />);
    
    expect(await screen.findByText("Smoke Test")).toBeInTheDocument();
    expect(mockApi.getPlans).toHaveBeenCalled();
  });

  it("shows the execution history", async () => {
    render(<QABrowserView api={mockApi as any} />);
    
    expect(await screen.findByText("passed")).toBeInTheDocument();
  });
});
