import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import RAGView from "./RAGView";

function jsonResponse(payload: unknown, status = 200) {
  return Promise.resolve(new Response(JSON.stringify(payload), { status, headers: { "Content-Type": "application/json" } }));
}

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/rag/repositories")) {
        return jsonResponse([{
          id: "repo-1",
          name: "Project Documentation",
          repo_type: "local_folder",
          path: "/docs",
          last_indexed_at: null,
          created_at: new Date().toISOString()
        }]);
      }
      if (url.endsWith("/api/rag/repositories/repo-1/documents")) return jsonResponse([]);
      if (url.endsWith("/api/rag/query")) {
        return jsonResponse({
          id: "ret-1",
          query: "test",
          results: [{ text: "Matched content", score: 0.9 }],
          created_at: new Date().toISOString()
        });
      }
      return jsonResponse([]);
    })
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("RAGView", () => {
  it("renders the repositories list", async () => {
    render(<RAGView />);
    
    expect(await screen.findByText("Project Documentation")).toBeInTheDocument();
  });

  it("shows the search input and button", async () => {
    render(<RAGView />);
    
    expect(await screen.findByPlaceholderText(/Pergunte qualquer coisa/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Buscar/ })).toBeInTheDocument();
  });
});
