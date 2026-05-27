import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import MCPView from "./MCPView";

function jsonResponse(payload: unknown, status = 200) {
  return Promise.resolve(new Response(JSON.stringify(payload), { status, headers: { "Content-Type": "application/json" } }));
}

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/mcp/servers")) return jsonResponse([]);
      if (url.endsWith("/api/mcp/patches")) {
        return jsonResponse([{
          id: "patch-1",
          agent_run_id: "run-1",
          file_path: "src/main.py",
          diff_content: "+ print('hello')",
          status: "pending",
          created_at: new Date().toISOString()
        }]);
      }
      if (url.endsWith("/api/mcp/file-logs")) return jsonResponse([]);
      return jsonResponse([]);
    })
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("MCPView", () => {
  it("renders the pending patches list", async () => {
    render(<MCPView />);
    
    expect(await screen.findByText("src/main.py")).toBeInTheDocument();
    expect(screen.getByText("+ print('hello')")).toBeInTheDocument();
  });

  it("shows buttons for approval and rejection", async () => {
    render(<MCPView />);
    
    expect(await screen.findByRole("button", { name: /Aprovar Patch/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Rejeitar/ })).toBeInTheDocument();
  });
});
