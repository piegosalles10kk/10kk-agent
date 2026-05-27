import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import ITILView from "./ITILView";

function jsonResponse(payload: unknown, status = 200) {
  return Promise.resolve(new Response(JSON.stringify(payload), { status, headers: { "Content-Type": "application/json" } }));
}

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/itil/dashboard")) {
        return jsonResponse({
          incidents_open: 5,
          changes_pending: 2,
          service_requests_open: 10,
          runbooks_active: 3
        });
      }
      if (url.endsWith("/api/itil/incidents")) return jsonResponse([]);
      if (url.endsWith("/api/itil/change-requests")) return jsonResponse([]);
      return jsonResponse([]);
    })
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("ITILView", () => {
  it("renders the dashboard stats correctly", async () => {
    render(<ITILView />);
    
    expect(await screen.findByText("ITIL Governance & Service Management")).toBeInTheDocument();
    expect(await screen.findByText("5")).toBeInTheDocument(); // Incidents open
    expect(screen.getByText("2")).toBeInTheDocument(); // Changes pending
  });

  it("shows tabs for navigation", async () => {
    render(<ITILView />);
    
    expect(await screen.findByRole("button", { name: "Overview" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Incidentes/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Gestão de Mudanças" })).toBeInTheDocument();
  });
});
