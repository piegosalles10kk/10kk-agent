import type { Agent, Team } from "./organization";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export type ChatThread = {
  id: string;
  title: string;
  thread_type: string;
  target_agent_id?: string | null;
  target_team_id?: string | null;
};

export type ChatMessage = {
  id: string;
  thread_id: string;
  sender_type: string;
  sender_agent_id?: string | null;
  content: string;
};

export type TrainingSession = {
  id: string;
  agent_id: string;
  created_by_agent_id?: string | null;
  status: string;
};

export type PromptVersion = {
  id: string;
  agent_id: string;
  version: number;
  content: string;
  source_session_id: string;
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init
  });
  if (!response.ok) {
    throw new Error(`Request failed with ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export const chatApi = {
  agents: () => request<Agent[]>("/api/agents"),
  teams: () => request<Team[]>("/api/teams"),
  threads: () => request<ChatThread[]>("/api/chats"),
  createThread: (payload: { title: string; thread_type?: string; target_agent_id?: string; target_team_id?: string }) =>
    request<ChatThread>("/api/chats", { method: "POST", body: JSON.stringify(payload) }),
  messages: (threadId: string) => request<ChatMessage[]>(`/api/chats/${threadId}/messages`),
  sendMessage: (threadId: string, content: string) =>
    request<ChatMessage[]>(`/api/chats/${threadId}/messages`, {
      method: "POST",
      body: JSON.stringify({ sender_type: "user", content })
    }),
  createTrainingSession: (agentId: string) =>
    request<TrainingSession>(`/api/agents/${agentId}/training-sessions`, { method: "POST", body: JSON.stringify({}) }),
  sendTrainingMessage: (sessionId: string, content: string) =>
    request(`/api/training-sessions/${sessionId}/messages`, {
      method: "POST",
      body: JSON.stringify({ sender_type: "user", content })
    }),
  summarizeTraining: (sessionId: string) =>
    request<PromptVersion>(`/api/training-sessions/${sessionId}/summarize`, { method: "POST" }),
  promptVersions: (agentId: string) => request<PromptVersion[]>(`/api/agents/${agentId}/prompt-versions`)
};
