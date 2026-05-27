import { BrainCircuit, CheckCircle2, Cpu, Loader2, Save, Send, SlidersHorizontal, Trash2 } from "lucide-react";
import { FormEvent, useEffect, useMemo, useRef, useState } from "react";

import { listModels, type LLMModel } from "../services/llmSettings";
import { organizationApi, type Organization } from "../services/organization";
import { platformApi, type ModelPlan, type ModelPlanPayload, type PlatformChatMessage } from "../services/platform";

export default function PlatformAIView() {
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [models, setModels] = useState<LLMModel[]>([]);
  const [organizationId, setOrganizationId] = useState("");
  const [managerModelId, setManagerModelId] = useState("");
  const [savedManagerModelId, setSavedManagerModelId] = useState("");
  const [messages, setMessages] = useState<PlatformChatMessage[]>([]);
  const [plan, setPlan] = useState<ModelPlan | null>(null);
  const [budget, setBudget] = useState(50);
  const [tokensPerAgent, setTokensPerAgent] = useState(500000);
  const [bias, setBias] = useState<ModelPlanPayload["performance_bias"]>("balanced");
  const [loading, setLoading] = useState<string | null>(null);
  const [statusText, setStatusText] = useState<string>("Pensando...");
  const [error, setError] = useState<string | null>(null);
  const [clearedAt, setClearedAt] = useState<string | null>(null);
  const chatEndRef = useRef<HTMLDivElement>(null);
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    if (organizationId) {
      setClearedAt(localStorage.getItem(`platform_chat_cleared_at_${organizationId}`));
    }
  }, [organizationId]);

  const visibleMessages = useMemo(() => {
    if (!clearedAt) return messages;
    const clearedTime = new Date(clearedAt).getTime();
    return messages.filter((m) => new Date(m.created_at).getTime() > clearedTime);
  }, [messages, clearedAt]);

  const payload: ModelPlanPayload = {
    monthly_budget_brl: budget,
    expected_monthly_tokens_per_agent: tokensPerAgent,
    performance_bias: bias
  };

  async function refresh(selectedId = organizationId) {
    const [orgs, nextModels, settings] = await Promise.all([
      organizationApi.organizations(),
      listModels(),
      platformApi.settings()
    ]);
    const nextId = selectedId || orgs[0]?.id || "";
    const availableModels = nextModels.filter((model) => model.is_enabled && model.is_available);
    const nextManagerModelId = settings.manager_model_id || pickManagerModel(availableModels);
    setOrganizations(orgs);
    setModels(availableModels);
    setSavedManagerModelId(settings.manager_model_id || "");
    setManagerModelId((current) => current || nextManagerModelId);
    setOrganizationId(nextId);
    if (nextId) setMessages(await platformApi.messages(nextId));
  }

  useEffect(() => {
    refresh().catch(() => setError("Nao consegui carregar a IA da plataforma."));
  }, []);

  useEffect(() => {
    const apiBase = (import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000").replace(/^http/, "ws");
    const ws = new WebSocket(`${apiBase}/api/platform/chat/ws`);
    wsRef.current = ws;
    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data) as {
          type: string; text?: string; agent?: string; session?: string;
          title?: string; stage?: string; label?: string; run_id?: string;
          task?: string; team?: string; question?: string;
        };
        if (data.type === "status" && data.text) {
          setStatusText(data.text);
        } else if (data.type === "agent_reply" && data.agent) {
          setStatusText(`${data.agent} respondeu`);
        } else if (data.type === "session_start") {
          setStatusText(`Sessão '${data.session}' iniciada`);
        } else if (data.type === "session_consensus") {
          setStatusText(`Consenso em '${data.session}'`);
        } else if (data.type === "session_escalated") {
          setStatusText(`Sessão '${data.session}' precisa do seu input`);
        } else if (data.type === "pipeline_created") {
          setStatusText(`Pipeline '${data.title}' criado`);
        } else if (data.type === "pipeline_stage") {
          setStatusText(`Pipeline avançou: ${data.label}`);
        } else if (data.type === "pipeline_completed") {
          setStatusText(`Pipeline '${data.title}' concluído!`);
        } else if (data.type === "task_created") {
          setStatusText(`Task criada: ${data.task}${data.team ? ` → ${data.team}` : ""}`);
        }
      } catch {
        // ignore malformed events
      }
    };
    ws.onclose = () => setStatusText("Pensando...");
    return () => ws.close();
  }, []);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [visibleMessages]);

  async function sendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const content = String(data.get("content") || "").trim();
    if (!content) return;
    form.reset();
    const pendingUser: PlatformChatMessage = {
      id: `pending-user-${Date.now()}`,
      organization_id: organizationId,
      role: "user",
      content,
      created_at: new Date().toISOString()
    };
    const pendingAssistant: PlatformChatMessage = {
      id: `pending-assistant-${Date.now()}`,
      organization_id: organizationId,
      role: "assistant",
      content: "__loading__",
      created_at: new Date().toISOString()
    };
    setMessages((current) => [...current, pendingUser, pendingAssistant]);
    setLoading("chat");
    setError(null);
    try {
      await platformApi.sendMessage(content, organizationId, managerModelId);
      setMessages(await platformApi.messages(organizationId));
    } catch (err: any) {
      setMessages((current) => current.filter((message) => message.id !== pendingAssistant.id));
      setError(err.message ?? "Falha no chat da plataforma.");
    } finally {
      setLoading(null);
    }
  }

  async function generatePlan(apply = false) {
    if (!organizationId) return;
    setLoading(apply ? "apply" : "plan");
    setError(null);
    try {
      const nextPlan = apply
        ? await platformApi.applyModelPlan(organizationId, payload)
        : await platformApi.modelPlan(organizationId, payload);
      setPlan(nextPlan);
      if (apply) await refresh(organizationId);
    } catch (err: any) {
      setError(err.message ?? "Falha ao planejar modelos.");
    } finally {
      setLoading(null);
    }
  }

  async function saveManagerModel() {
    if (!managerModelId) return;
    setLoading("save-manager-model");
    setError(null);
    try {
      const settings = await platformApi.saveSettings({ manager_model_id: managerModelId });
      setSavedManagerModelId(settings.manager_model_id || "");
    } catch (err: any) {
      setError(err.message ?? "Falha ao salvar a LLM da IA gerente.");
    } finally {
      setLoading(null);
    }
  }

  return (
    <div className="flex h-[calc(100vh-150px)] min-h-0 flex-col gap-6 overflow-hidden">
      <div className="flex shrink-0 items-start justify-between gap-4">
        <div>
          <h3 className="text-lg font-semibold">Platform AI Manager</h3>
          <p className="mt-1 text-sm text-slate-600">
            Converse com a IA gerente da plataforma e deixe ela escolher modelos por agente com base em orçamento e desempenho.
          </p>
        </div>
        <div className="grid w-[680px] max-w-[58vw] grid-cols-[minmax(0,1fr)_minmax(0,1.25fr)_auto] items-end gap-3">
          <label className="grid gap-1 text-xs font-semibold uppercase text-slate-500">
            Organizacao
            <select
              value={organizationId}
              onChange={async (event) => {
                setOrganizationId(event.target.value);
                setMessages(await platformApi.messages(event.target.value));
                setPlan(null);
              }}
              className="h-10 rounded-md border border-line bg-white px-3 text-sm font-normal normal-case text-slate-900"
            >
              {organizations.map((organization) => (
                <option key={organization.id} value={organization.id}>{organization.name}</option>
              ))}
            </select>
          </label>
          <label className="grid gap-1 text-xs font-semibold uppercase text-slate-500">
            LLM da IA gerente
            <select
              value={managerModelId}
              onChange={(event) => setManagerModelId(event.target.value)}
              className="h-10 rounded-md border border-line bg-white px-3 text-sm font-normal normal-case text-slate-900"
            >
              {models.map((model) => (
                <option key={model.id} value={model.id}>
                  {model.provider_name} / {model.display_name}
                </option>
              ))}
            </select>
          </label>
          <button
            type="button"
            onClick={saveManagerModel}
            disabled={!managerModelId || loading === "save-manager-model"}
            className="flex h-10 items-center gap-2 rounded-md bg-ink px-3 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:opacity-60"
            title="Salvar esta LLM como modelo fixo da IA gerente"
          >
            <Save className="h-4 w-4" />
            {loading === "save-manager-model" ? "Salvando" : managerModelId === savedManagerModelId ? "Salvo" : "Salvar"}
          </button>
        </div>
      </div>

      {error ? <div role="alert" data-error-banner className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div> : null}

      <div className="grid min-h-0 flex-1 grid-cols-[minmax(0,1fr)_360px] gap-4 overflow-hidden">
        <section className="flex min-h-0 flex-col rounded-md border border-line bg-white p-5" aria-label="Platform manager chat">
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <BrainCircuit className="h-5 w-5 text-signal" />
              <h4 className="font-semibold">Chat da IA gerente</h4>
            </div>
            <button
              type="button"
              disabled={loading === "clear-chat"}
              onClick={async () => {
                if (!confirm("Arquivar este chat no banco vetorial e apagar as mensagens?")) return;
                setLoading("clear-chat");
                try {
                  await platformApi.clearChat(organizationId || undefined);
                  localStorage.removeItem(`platform_chat_cleared_at_${organizationId}`);
                  setClearedAt(null);
                  setMessages([]);
                } catch (e) {
                  setError(e instanceof Error ? e.message : "Erro ao limpar chat");
                } finally {
                  setLoading(null);
                }
              }}
              className="flex h-9 items-center gap-2 rounded-md border border-line px-3 text-sm font-semibold text-slate-600 disabled:opacity-50"
              title="Arquiva o histórico no banco vetorial e apaga as mensagens"
            >
              {loading === "clear-chat" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4" />}
              {loading === "clear-chat" ? "Arquivando..." : "Limpar chat"}
            </button>
          </div>
          <div className="mt-4 flex-1 space-y-3 overflow-y-auto rounded-md bg-panel p-3">
            {visibleMessages.length === 0 ? (
              <p className="text-sm text-slate-500">Pergunte sobre orçamento, estrutura, riscos, QA, DevOps ou próximos passos.</p>
            ) : null}
            {visibleMessages.map((message) => (
              <div
                key={message.id}
                className={[
                  "relative max-w-[85%] rounded-md p-3 text-sm leading-6",
                  message.role === "user" ? "ml-auto bg-ink text-white" : "bg-white text-slate-700"
                ].join(" ")}
              >
                <div className="flex items-center justify-between gap-4">
                  <p className="text-xs font-semibold uppercase opacity-70">{message.role === "user" ? "Voce" : "Platform AI"}</p>
                  {message.role === "assistant" && message.tokens_used ? (
                    <span className="flex items-center gap-1 text-[10px] font-medium text-slate-400" title="Tokens usados nesta resposta">
                      <Cpu className="h-3 w-3" />
                      {message.tokens_used} tokens
                    </span>
                  ) : null}
                </div>
                {message.content === "__loading__" ? (
                  <p className="mt-1 flex items-center gap-2 text-slate-500">
                    <Loader2 className="h-4 w-4 animate-spin" />
                    {statusText}
                  </p>
                ) : (
                  <p className="mt-1 whitespace-pre-wrap">{message.content}</p>
                )}
              </div>
            ))}
            <div ref={chatEndRef} />
          </div>
          <form className="mt-3 flex gap-2" onSubmit={sendMessage}>
            <input
              name="content"
              required
              className="h-10 flex-1 rounded-md border border-line px-3"
              placeholder="Fale com a IA que gerencia todos os agentes"
            />
            <button className="flex h-10 items-center gap-2 rounded-md bg-ink px-3 text-sm font-semibold text-white">
              <Send className="h-4 w-4" />
              {loading === "chat" ? "Enviando" : "Enviar"}
            </button>
          </form>
        </section>

        <aside className="flex min-h-0 flex-col gap-4 overflow-hidden">
          <section className="shrink-0 rounded-md border border-line bg-white p-5">
            <div className="flex items-center gap-2">
              <SlidersHorizontal className="h-5 w-5 text-signal" />
              <h4 className="font-semibold">Plano de modelos</h4>
            </div>
            <div className="mt-4 grid gap-3">
              <label className="grid gap-1 text-sm font-medium">
                Orcamento mensal em R$
                <input type="number" min={0} value={budget} onChange={(event) => setBudget(Number(event.target.value))} className="h-10 rounded-md border border-line px-3" />
              </label>
              <label className="grid gap-1 text-sm font-medium">
                Tokens/mes por agente
                <input type="number" min={1000} value={tokensPerAgent} onChange={(event) => setTokensPerAgent(Number(event.target.value))} className="h-10 rounded-md border border-line px-3" />
              </label>
              <label className="grid gap-1 text-sm font-medium">
                Perfil
                <select value={bias} onChange={(event) => setBias(event.target.value as ModelPlanPayload["performance_bias"])} className="h-10 rounded-md border border-line px-3">
                  <option value="economy">Economia</option>
                  <option value="balanced">Balanceado</option>
                  <option value="performance">Performance</option>
                </select>
              </label>
              <button type="button" onClick={() => generatePlan(false)} className="h-10 rounded-md border border-line px-3 text-sm font-semibold">
                {loading === "plan" ? "Calculando..." : "Gerar plano"}
              </button>
              <button type="button" onClick={() => generatePlan(true)} className="flex h-10 items-center justify-center gap-2 rounded-md bg-ink px-3 text-sm font-semibold text-white">
                <CheckCircle2 className="h-4 w-4" />
                {loading === "apply" ? "Aplicando..." : "Aplicar modelos"}
              </button>
            </div>
          </section>

          {plan ? (
            <section className="min-h-0 flex-1 overflow-y-auto rounded-md border border-line bg-white p-5">
              <p className="text-sm font-semibold">Estimativa total: R$ {plan.expected_total_cost_brl.toFixed(2)}</p>
              <p className="mt-1 text-xs text-slate-500">Orcamento: R$ {plan.monthly_budget_brl.toFixed(2)}</p>
              {plan.warnings.map((warning) => (
                <p key={warning} className="mt-2 rounded bg-amber-50 p-2 text-xs font-medium text-amber-700">{warning}</p>
              ))}
              <div className="mt-4 space-y-2">
                {plan.recommendations.map((item) => (
                  <article key={item.agent_id} className="rounded-md border border-line p-3 text-sm">
                    <p className="font-semibold">{item.agent_name}</p>
                    <p className="text-xs text-slate-500">{item.team_name} / {item.role_name}</p>
                    <p className="mt-2 text-xs font-semibold">{item.recommended_model_name ?? "Sem modelo"}</p>
                    <p className="mt-1 text-xs text-slate-600">R$ {item.expected_monthly_cost_brl.toFixed(2)} / mes</p>
                    <p className="mt-2 text-xs text-slate-500">{item.reason}</p>
                  </article>
                ))}
              </div>
            </section>
          ) : null}
        </aside>
      </div>
    </div>
  );
}

function managerModelScore(model: LLMModel) {
  const name = model.model_name.toLowerCase();
  if (name.includes("gpt-5.5-pro") || name.includes("gpt-5.4-pro") || name.includes("gpt-5.2-pro") || name.includes("gpt-5-pro")) return 60;
  if (name.includes("gpt-5.5")) return 55;
  if (name.includes("gpt-5.4")) return 54;
  if (name.includes("gpt-5.3")) return 53;
  if (name.includes("gpt-5.2")) return 52;
  if (name.includes("gpt-5.1")) return 51;
  if (name.includes("gpt-5")) return 50;
  if (name.includes("o3") || name.includes("o4")) return name.includes("mini") ? 32 : 45;
  if (name.includes("gpt-4o") && !name.includes("mini")) return 40;
  if (name.includes("pro")) return 30;
  if (name.includes("mini") || name.includes("haiku")) return 20;
  if (name.includes("flash")) return 10;
  return model.is_default ? 5 : 1;
}

function pickManagerModel(models: LLMModel[]) {
  return [...models].sort((a, b) => managerModelScore(b) - managerModelScore(a))[0]?.id ?? "";
}
