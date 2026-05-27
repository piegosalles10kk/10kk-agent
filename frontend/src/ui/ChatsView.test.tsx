import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ChatsView } from "./ChatsView";

const agent = {
  id: "agent-1",
  team_id: "team-1",
  role_id: "role-1",
  model_id: "model-1",
  name: "QA Manager",
  initial_prompt: "",
  status: "active",
  role_name: "QA Manager",
  model_name: "gpt-4.1-mini"
};
const team = { id: "team-1", department_id: "dep-1", name: "Browser QA", objective: "Test", team_type: "qa" };
const thread = { id: "thread-1", title: "DM QA Manager", thread_type: "operational", target_agent_id: "agent-1", target_team_id: null };
const message = { id: "msg-1", thread_id: "thread-1", sender_type: "user", sender_agent_id: null, content: "Run smoke tests" };
const reply = { id: "msg-2", thread_id: "thread-1", sender_type: "agent", sender_agent_id: "agent-1", content: "QA Manager: received your instruction." };
const promptVersion = {
  id: "prompt-1",
  agent_id: "agent-1",
  version: 1,
  content: "Training summary: Always ask for scope",
  source_session_id: "training-1"
};

function jsonResponse(payload: unknown, status = 200) {
  return Promise.resolve(new Response(JSON.stringify(payload), { status, headers: { "Content-Type": "application/json" } }));
}

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (init?.method === "POST" && url.endsWith("/api/chats")) return jsonResponse(thread, 201);
      if (init?.method === "POST" && url.endsWith("/api/chats/thread-1/messages")) return jsonResponse([message, reply], 201);
      if (init?.method === "POST" && url.endsWith("/api/agents/agent-1/training-sessions")) {
        return jsonResponse({ id: "training-1", agent_id: "agent-1", status: "open" }, 201);
      }
      if (init?.method === "POST" && url.endsWith("/api/training-sessions/training-1/messages")) return jsonResponse({}, 201);
      if (init?.method === "POST" && url.endsWith("/api/training-sessions/training-1/summarize")) return jsonResponse(promptVersion, 201);
      if (url.endsWith("/api/agents/agent-1/prompt-versions")) return jsonResponse([promptVersion]);
      if (url.endsWith("/api/agents")) return jsonResponse([agent]);
      if (url.endsWith("/api/teams")) return jsonResponse([team]);
      if (url.endsWith("/api/chats")) return jsonResponse([thread]);
      if (url.endsWith("/api/chats/thread-1/messages")) return jsonResponse([message]);
      return jsonResponse([]);
    })
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("Chats View", () => {
  it("test_chat_page_renders", async () => {
    render(<ChatsView />);

    expect(await screen.findByRole("heading", { name: "Teams & Chats" })).toBeInTheDocument();
    expect(await screen.findByText("DM QA Manager")).toBeInTheDocument();
  });

  it("test_send_message_input", async () => {
    const user = userEvent.setup();
    render(<ChatsView />);

    await user.type(await screen.findByPlaceholderText("Message"), "Run smoke tests");
    await user.click(screen.getByRole("button", { name: "Send" }));

    await waitFor(() =>
      expect(vi.mocked(fetch).mock.calls.some(([url, init]) => String(url).endsWith("/api/chats/thread-1/messages") && (init as RequestInit)?.method === "POST")).toBe(true)
    );
  });

  it("test_training_chat_badge", async () => {
    render(<ChatsView />);

    expect(await screen.findByRole("heading", { name: "Training Chat" })).toBeInTheDocument();
  });

  it("test_prompt_version_list", async () => {
    const user = userEvent.setup();
    render(<ChatsView />);

    await user.click(await screen.findByRole("button", { name: "Start Training" }));
    await user.type(screen.getByPlaceholderText("Training note"), "Always ask for scope");
    await user.click(screen.getByRole("button", { name: "Add Note" }));
    await user.click(screen.getByRole("button", { name: "Summarize Training" }));

    expect(await screen.findByText("Prompt v1")).toBeInTheDocument();
    expect(await screen.findByText("Training summary: Always ask for scope")).toBeInTheDocument();
  });
});
