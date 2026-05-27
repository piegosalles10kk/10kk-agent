import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import HumanApprovalView from "./HumanApprovalView";

function jsonResponse(payload: unknown, status = 200) {
  return Promise.resolve(new Response(JSON.stringify(payload), { status, headers: { "Content-Type": "application/json" } }));
}

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/human-questions")) return jsonResponse([]);
      if (url.endsWith("/api/approval-requests")) return jsonResponse([]);
      return jsonResponse([]);
    })
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("HumanApprovalView", () => {
  it("renders the header and tabs correctly", async () => {
    render(<HumanApprovalView />);
    
    expect(await screen.findByText("Human-in-the-Loop")).toBeInTheDocument();
    expect(screen.getByText("Perguntas Pendentes")).toBeInTheDocument();
    expect(screen.getByText("Aprovações Críticas")).toBeInTheDocument();
  });

  it("shows empty state message when there are no questions", async () => {
    render(<HumanApprovalView />);
    
    const emptyMessage = await screen.findByText("Nenhuma pergunta pendente no momento.");
    expect(emptyMessage).toBeInTheDocument();
  });
});
