import { Bot, Loader2, MessageSquare, Send, Trash2, UsersRound } from "lucide-react";
import type { ComponentType, ReactNode } from "react";
import { FormEvent, useEffect, useMemo, useRef, useState } from "react";

import { chatApi, type ChatMessage, type ChatThread, type PromptVersion, type TrainingSession } from "../services/chats";
import type { Agent, Team } from "../services/organization";

export function ChatsView() {
  const [agents, setAgents] = useState<Agent[]>([]);
  const [teams, setTeams] = useState<Team[]>([]);
  const [threads, setThreads] = useState<ChatThread[]>([]);
  const [activeThreadId, setActiveThreadId] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [trainingSession, setTrainingSession] = useState<TrainingSession | null>(null);
  const [promptVersions, setPromptVersions] = useState<PromptVersion[]>([]);
  const [selectedAgentId, setSelectedAgentId] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [hiddenMessageIds, setHiddenMessageIds] = useState<string[]>([]);
  const chatEndRef = useRef<HTMLDivElement>(null);
  const visibleMessages = useMemo(
    () => messages.filter((message) => !hiddenMessageIds.includes(message.id)),
    [messages, hiddenMessageIds]
  );

  async function refresh() {
    const [nextAgents, nextTeams, nextThreads] = await Promise.all([chatApi.agents(), chatApi.teams(), chatApi.threads()]);
    setAgents(nextAgents);
    setTeams(nextTeams);
    setThreads(nextThreads);
    setSelectedAgentId((current) => current || nextAgents[0]?.id || "");
    const threadId = activeThreadId || nextThreads[0]?.id || "";
    setActiveThreadId(threadId);
    setHiddenMessageIds(loadHiddenChatMessages(threadId));
    if (threadId) {
      setMessages(await chatApi.messages(threadId));
    }
  }

  useEffect(() => {
    refresh().catch(() => setError("Could not load chats"));
  }, []);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [visibleMessages]);

  async function createAgentChat(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const agentId = String(data.get("agent_id"));
    const agent = agents.find((item) => item.id === agentId);
    const thread = await chatApi.createThread({ title: `DM ${agent?.name ?? "Agent"}`, target_agent_id: agentId });
    setActiveThreadId(thread.id);
    setHiddenMessageIds(loadHiddenChatMessages(thread.id));
    await refresh();
    setMessages(await chatApi.messages(thread.id));
  }

  async function createTeamChat(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const teamId = String(data.get("team_id"));
    const team = teams.find((item) => item.id === teamId);
    const thread = await chatApi.createThread({ title: `#${team?.name ?? "team"}`, target_team_id: teamId });
    setActiveThreadId(thread.id);
    setHiddenMessageIds(loadHiddenChatMessages(thread.id));
    await refresh();
    setMessages(await chatApi.messages(thread.id));
  }

  async function sendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    if (!activeThreadId) return;
    const content = String(data.get("content") || "").trim();
    if (!content) return;
    form.reset();
    const pendingUser: ChatMessage = {
      id: `pending-user-${Date.now()}`,
      thread_id: activeThreadId,
      sender_type: "user",
      content
    };
    const pendingAgent: ChatMessage = {
      id: `pending-agent-${Date.now()}`,
      thread_id: activeThreadId,
      sender_type: "agent",
      content: "__loading__"
    };
    setMessages((current) => [...current, pendingUser, pendingAgent]);
    try {
      await chatApi.sendMessage(activeThreadId, content);
      setMessages(await chatApi.messages(activeThreadId));
    } catch {
      setMessages((current) => current.filter((message) => message.id !== pendingAgent.id));
      setError("Could not send message");
    }
  }

  async function startTraining(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const agentId = String(data.get("agent_id"));
    setSelectedAgentId(agentId);
    const session = await chatApi.createTrainingSession(agentId);
    setTrainingSession(session);
    setPromptVersions(await chatApi.promptVersions(agentId));
  }

  async function sendTraining(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!trainingSession) return;
    const form = event.currentTarget;
    const data = new FormData(form);
    await chatApi.sendTrainingMessage(trainingSession.id, String(data.get("content")));
    form.reset();
  }

  async function summarizeTraining() {
    if (!trainingSession) return;
    await chatApi.summarizeTraining(trainingSession.id);
    setPromptVersions(await chatApi.promptVersions(selectedAgentId));
  }

  return (
    <div className="space-y-6">
      <div>
        <h3 className="text-lg font-semibold">Teams & Chats</h3>
        <p className="mt-1 text-sm text-slate-600">Operational conversations and agent training sessions.</p>
      </div>

      {error ? <div role="alert" className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div> : null}

      <div className="grid min-h-[calc(100vh-250px)] grid-cols-[280px_1fr] gap-4">
        <aside className="space-y-4">
          <Panel title="New Agent Chat" icon={Bot}>
            <form aria-label="Create agent chat" className="grid gap-3" onSubmit={createAgentChat}>
              <Select name="agent_id" label="Agent" options={agents.map((agent) => [agent.id, agent.name])} />
              <Submit label="Open Agent Chat" />
            </form>
          </Panel>

          <Panel title="New Team Chat" icon={UsersRound}>
            <form aria-label="Create team chat" className="grid gap-3" onSubmit={createTeamChat}>
              <Select name="team_id" label="Team" options={teams.map((team) => [team.id, team.name])} />
              <Submit label="Open Team Chat" />
            </form>
          </Panel>

          <Panel title="Threads" icon={MessageSquare}>
            <div className="grid gap-2">
              {threads.map((thread) => (
                <button
                  key={thread.id}
                  type="button"
                  onClick={async () => {
                    setActiveThreadId(thread.id);
                    setHiddenMessageIds(loadHiddenChatMessages(thread.id));
                    setMessages(await chatApi.messages(thread.id));
                  }}
                  className="rounded-md border border-line px-3 py-2 text-left text-sm font-medium"
                >
                  {thread.title}
                </button>
              ))}
            </div>
          </Panel>
        </aside>

        <section className="flex min-h-0 flex-col rounded-md border border-line bg-white p-5" aria-label="Operational chat">
          <div className="flex items-center justify-between gap-3">
            <h4 className="font-semibold">Operational Chat</h4>
            <button
              type="button"
              onClick={() => {
                const nextHidden = Array.from(new Set([...hiddenMessageIds, ...messages.map((message) => message.id)]));
                if (activeThreadId) saveHiddenChatMessages(activeThreadId, nextHidden);
                setHiddenMessageIds(nextHidden);
              }}
              className="flex h-9 items-center gap-2 rounded-md border border-line px-3 text-sm font-semibold text-slate-600"
              title="Clear only the visible conversation"
            >
              <Trash2 className="h-4 w-4" />
              Clear chat
            </button>
          </div>
          <div className="mt-4 flex-1 space-y-2 overflow-y-auto rounded-md bg-panel p-3">
            {visibleMessages.length === 0 ? <p className="text-sm text-slate-500">No messages yet.</p> : null}
            {visibleMessages.map((message) => (
              <div key={message.id} className="rounded-md bg-white p-3 text-sm">
                <span className="font-semibold">{message.sender_type}</span>:{" "}
                {message.content === "__loading__" ? (
                  <span className="inline-flex items-center gap-2 text-slate-500">
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    respondendo...
                  </span>
                ) : message.content}
              </div>
            ))}
            <div ref={chatEndRef} />
          </div>
          <form aria-label="Send chat message" className="mt-3 flex gap-2" onSubmit={sendMessage}>
            <input name="content" required className="h-10 flex-1 rounded-md border border-line px-3" placeholder="Message" />
            <button className="flex h-10 items-center gap-2 rounded-md bg-ink px-3 text-sm font-semibold text-white">
              <Send className="h-4 w-4" />
              Send
            </button>
          </form>
        </section>
      </div>

      <section className="rounded-md border border-line bg-white p-5" aria-label="Training chat">
        <h4 className="font-semibold">Training Chat</h4>
        <div className="mt-4 grid grid-cols-[280px_1fr] gap-4">
          <form aria-label="Start training" className="grid content-start gap-3" onSubmit={startTraining}>
            <Select name="agent_id" label="Training agent" options={agents.map((agent) => [agent.id, agent.name])} />
            <Submit label="Start Training" />
          </form>
          <div>
            <form aria-label="Send training message" className="flex gap-2" onSubmit={sendTraining}>
              <input name="content" required className="h-10 flex-1 rounded-md border border-line px-3" placeholder="Training note" />
              <button className="rounded-md bg-ink px-3 text-sm font-semibold text-white">Add Note</button>
            </form>
            <button type="button" onClick={summarizeTraining} className="mt-3 h-10 rounded-md border border-line px-3 text-sm font-semibold">
              Summarize Training
            </button>
            <div className="mt-4 space-y-2">
              {promptVersions.map((version) => (
                <article key={version.id} className="rounded-md border border-line p-3 text-sm">
                  <p className="font-semibold">Prompt v{version.version}</p>
                  <p className="mt-1 text-slate-600">{version.content}</p>
                </article>
              ))}
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}

function Panel({ title, icon: Icon, children }: { title: string; icon: ComponentType<{ className?: string }>; children: ReactNode }) {
  return (
    <article className="rounded-md border border-line bg-white p-4">
      <div className="mb-3 flex items-center gap-2">
        <Icon className="h-4 w-4 text-signal" />
        <h4 className="font-semibold">{title}</h4>
      </div>
      {children}
    </article>
  );
}

function Select({ name, label, options }: { name: string; label: string; options: string[][] }) {
  return (
    <label className="grid gap-1 text-sm font-medium">
      {label}
      <select key={options.map(([value]) => value).join("|")} name={name} defaultValue={options[0]?.[0] ?? ""} className="h-10 rounded-md border border-line px-3" required>
        <option value="" disabled>Select</option>
        {options.map(([value, text]) => (
          <option key={value} value={value}>
            {text}
          </option>
        ))}
      </select>
    </label>
  );
}

function Submit({ label }: { label: string }) {
  return <button className="h-10 rounded-md bg-ink px-3 text-sm font-semibold text-white">{label}</button>;
}

function hiddenChatKey(threadId: string) {
  return `operational-chat-hidden:${threadId}`;
}

function loadHiddenChatMessages(threadId: string) {
  if (!threadId) return [];
  try {
    const parsed = JSON.parse(localStorage.getItem(hiddenChatKey(threadId)) || "[]");
    return Array.isArray(parsed) ? parsed.filter((item) => typeof item === "string") : [];
  } catch {
    return [];
  }
}

function saveHiddenChatMessages(threadId: string, ids: string[]) {
  if (!threadId) return;
  localStorage.setItem(hiddenChatKey(threadId), JSON.stringify(ids));
}
