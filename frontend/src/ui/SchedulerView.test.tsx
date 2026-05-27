import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import SchedulerView from "./SchedulerView";

function jsonResponse(payload: unknown, status = 200) {
  return Promise.resolve(new Response(JSON.stringify(payload), { status, headers: { "Content-Type": "application/json" } }));
}

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/scheduler/dashboard")) {
        return jsonResponse({
          total_jobs: 10,
          active_jobs: 8,
          executions_today: 45,
          failed_executions_today: 2
        });
      }
      if (url.endsWith("/api/scheduler/jobs")) return jsonResponse([]);
      if (url.endsWith("/api/scheduler/executions")) return jsonResponse([]);
      return jsonResponse([]);
    })
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("SchedulerView", () => {
  it("renders the dashboard stats correctly", async () => {
    render(<SchedulerView />);
    
    expect(await screen.findByText("Scheduler & Crons")).toBeInTheDocument();
    expect(await screen.findByText("10")).toBeInTheDocument(); // Total jobs
    expect(screen.getByText("45")).toBeInTheDocument(); // Executions today
  });

  it("shows tabs for jobs and history", async () => {
    render(<SchedulerView />);
    
    expect(await screen.findByText("Jobs Agendados")).toBeInTheDocument();
    expect(screen.getByText("Histórico de Execução")).toBeInTheDocument();
  });
});
