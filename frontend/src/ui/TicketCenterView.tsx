import { useEffect, useRef, useState, type ReactNode } from "react";
import {
  Bot, FileText, User, X, Flag, Clock, AlertTriangle,
  MessageSquare, Paperclip, Shield, Server, Wrench,
  ExternalLink, CheckCircle, Play, Plus, Trash2,
  Circle, Loader2, XCircle
} from "lucide-react";
import {
  pipelineApi,
  type TaskBoardItem,
  type TaskStatus,
  type EvidenceEntry,
} from "../services/pipeline";
import { itilApi, type Incident } from "../services/itil";
import { MarkdownView } from "./MarkdownRenderer";

const BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

const COLUMNS: { status: TaskStatus; label: string; bg: string; badge: string; icon: ReactNode }[] = [
  { status: "unassigned",  label: "Backlog",         bg: "bg-slate-50",   badge: "bg-slate-200 text-slate-700", icon: <Flag size={12} /> },
  { status: "assigned",    label: "Atribuido",       bg: "bg-blue-50",    badge: "bg-blue-200 text-blue-700",   icon: <User size={12} /> },
  { status: "analyzing",   label: "Analisando",      bg: "bg-purple-50",  badge: "bg-purple-200 text-purple-700", icon: <AlertTriangle size={12} /> },
  { status: "in_progress", label: "Executando",      bg: "bg-amber-50",   badge: "bg-amber-200 text-amber-700", icon: <Bot size={12} /> },
  { status: "review",      label: "Revisao",         bg: "bg-orange-50",  badge: "bg-orange-200 text-orange-700", icon: <ExternalLink size={12} /> },
  { status: "completed",   label: "Finalizado",      bg: "bg-green-50",   badge: "bg-green-200 text-green-700", icon: <CheckCircle size={12} /> },
];

const SOURCE_ICONS: Record<string, ReactNode> = {
  platform_ai: <Bot size={12} className="text-violet-500" />,
  itil: <Shield size={12} className="text-rose-500" />,
  qa: <Server size={12} className="text-blue-500" />,
  manual: <User size={12} className="text-slate-400" />,
  monitor: <Wrench size={12} className="text-amber-500" />,
};

function fmt(iso: string) {
  if (!iso) return "";
  return new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
}

interface TicketStep {
  id: string; ticket_id: string; step_order: string;
  title: string; description?: string; status: string;
  assigned_agent_id?: string; output?: string; error?: string;
  evidence?: Array<{ from: string; to: string; output?: string; timestamp: string }>;
  started_at?: string; completed_at?: string; created_at: string;
}

const BASE_API = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

async function apiRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(`${BASE_API}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init,
  });
  if (!r.ok) throw new Error(`${r.status}`);
  return r.json();
}

export function TicketCenterView() {
  const [tickets, setTickets] = useState<TaskBoardItem[]>([]);
  const [detail, setDetail] = useState<TaskBoardItem | null>(null);
  const [loading, setLoading] = useState(true);
  const [dragTicket, setDragTicket] = useState<string | null>(null);
  const [steps, setSteps] = useState<TicketStep[]>([]);
  const [newStepTitle, setNewStepTitle] = useState("");
  const [showCreate, setShowCreate] = useState(false);
  const [createTitle, setCreateTitle] = useState("");
  const [createDesc, setCreateDesc] = useState("");
  const [stepDesc, setStepDesc] = useState("");
  const [autoAssigning, setAutoAssigning] = useState<string | null>(null);
  const [phraseIdx, setPhraseIdx] = useState(0);
  const refetchTimer = useRef<number | null>(null);
  const phraseTimer = useRef<number | null>(null);

  const LOADING_PHRASES = [
    "Analisando o curriculo dos agentes...",
    "Perguntando pro GPT qual o melhor time...",
    "Consultando a bola de cristal organizacional...",
    "Vendo quem ta disponivel e nao ta no cafe...",
    "Jogando cara ou coroa entre os times...",
    "Calculando a compatibilidade astrologica do ticket...",
    "Perguntando pro estagiario qual o melhor departamento...",
    "O agente esta se arrumando, so um minuto...",
    "Debatendo internamente quem merece essa task...",
    "Fazendo uma votacao entre os agentes (so um vota)...",
    "Analisando quem entregou mais tasks essa semana...",
    "Verificando se alguem do time de QA quer virar DevOps...",
    "Quase la... o agente so foi tomar um water...",
  ];

  const fetchAll = async () => {
    try {
      const board = await pipelineApi.boardTasks();
      setTickets(board);
    } catch {}
    setLoading(false);
  };

  useEffect(() => {
    fetchAll();
    refetchTimer.current = window.setInterval(fetchAll, 8000);
    return () => { if (refetchTimer.current) clearInterval(refetchTimer.current); };
  }, []);

  const moveTicket = async (ticketId: string, newStatus: TaskStatus) => {
    try {
      await pipelineApi.updateTaskStatus(ticketId, newStatus);
      setTickets(prev => prev.map(t => t.id === ticketId ? { ...t, status: newStatus } : t));
    } catch {}
  };

  const claimTicket = async (ticketId: string, name: string) => {
    try {
      await pipelineApi.claimTask(ticketId, undefined, name);
      fetchAll();
    } catch {}
  };

  const openDetail = async (ticket: TaskBoardItem) => {
    setDetail(ticket);
    try {
      const s = await apiRequest<TicketStep[]>(`/api/pipelines/tasks/${ticket.id}/steps`);
      setSteps(s);
    } catch { setSteps([]); }
  };

  const addStep = async () => {
    if (!newStepTitle.trim() || !detail) return;
    try {
      await apiRequest(`/api/pipelines/tasks/${detail.id}/steps`, { method: "POST", body: JSON.stringify({ title: newStepTitle, description: stepDesc }) });
      setNewStepTitle("");
      setStepDesc("");
      const s = await apiRequest<TicketStep[]>(`/api/pipelines/tasks/${detail.id}/steps`);
      setSteps(s);
    } catch {}
  };

  const updateStep = async (stepId: string, status: string) => {
    if (!detail) return;
    try {
      await apiRequest(`/api/pipelines/tasks/${detail.id}/steps/${stepId}`, { method: "PATCH", body: JSON.stringify({ status }) });
      const s = await apiRequest<TicketStep[]>(`/api/pipelines/tasks/${detail.id}/steps`);
      setSteps(s);
      fetchAll(); // refresh board to reflect auto-status changes
    } catch {}
  };

  const autoAssign = async (ticketId: string) => {
    setAutoAssigning(ticketId);
    setPhraseIdx(0);
    let idx = 0;
    phraseTimer.current = window.setInterval(() => {
      idx = (idx + 1) % LOADING_PHRASES.length;
      setPhraseIdx(idx);
    }, 1500 + Math.random() * 1500);
    try {
      await apiRequest(`/api/pipelines/tasks/${ticketId}/auto-assign`, { method: "POST" });
    } catch { /* ignore */ }
    if (phraseTimer.current) clearInterval(phraseTimer.current);
    setAutoAssigning(null);
    fetchAll();
  };

  const createTicket = async () => {
    if (!createTitle.trim()) return;
    try {
      await apiRequest(`/api/pipelines/tickets`, { method: "POST", body: JSON.stringify({ title: createTitle, description: createDesc, task_type: "task", priority: "p2" }) });
      setCreateTitle(""); setCreateDesc(""); setShowCreate(false);
      fetchAll();
    } catch {}
  };

  const deleteTicket = async (ticketId: string) => {
    try {
      await fetch(`${BASE_API}/api/pipelines/tickets/${ticketId}`, { method: "DELETE" });
      setDetail(null);
      fetchAll();
    } catch {}
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-slate-900"></div>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full bg-slate-50">
      {/* Header */}
      <div className="flex items-center justify-between px-6 py-4 border-b border-slate-200 bg-white">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Tickets</h2>
          <p className="text-xs text-slate-500">Kanban unificado de ITIL, Pipeline e Tasks</p>
        </div>
        <div className="flex gap-3 items-center">
          <div className="flex gap-3 text-xs text-slate-500">
            <span className="flex items-center gap-1"><Flag size={12} /> {tickets.filter(t => t.status === "unassigned").length} backlog</span>
            <span className="flex items-center gap-1"><Bot size={12} /> {tickets.filter(t => t.status === "in_progress").length} em execucao</span>
            <span className="flex items-center gap-1"><CheckCircle size={12} /> {tickets.filter(t => t.status === "completed").length} finalizados</span>
          </div>
          <button onClick={() => setShowCreate(true)} className="bg-slate-900 text-white px-4 py-2 rounded-xl text-xs font-bold hover:bg-slate-800 flex items-center gap-1">
            <Plus size={14} /> Novo Ticket
          </button>
        </div>
      </div>

      {/* Kanban Board */}
      <div className="flex-1 overflow-x-auto p-4">
        <div className="flex gap-4 h-full min-h-[500px]" style={{ minWidth: COLUMNS.length * 260 }}>
          {COLUMNS.map(col => {
            const colTickets = tickets.filter(t => t.status === col.status);
            return (
              <div
                key={col.status}
                className={`flex flex-col w-[250px] shrink-0 rounded-2xl ${col.bg} border border-slate-200`}
                onDragOver={e => { e.preventDefault(); e.dataTransfer.dropEffect = "move"; }}
                onDrop={e => {
                  const ticketId = e.dataTransfer.getData("ticketId");
                  if (ticketId) moveTicket(ticketId, col.status);
                }}
              >
                <div className="flex items-center justify-between px-4 py-3 border-b border-slate-200/50">
                  <div className="flex items-center gap-2">
                    {col.icon}
                    <span className="text-xs font-bold text-slate-700">{col.label}</span>
                  </div>
                  <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${col.badge}`}>{colTickets.length}</span>
                </div>
                <div className="flex-1 overflow-y-auto p-2 space-y-2">
                  {colTickets.map(ticket => (
                    <div
                      key={ticket.id}
                      draggable
                      onDragStart={e => { e.dataTransfer.setData("ticketId", ticket.id); setDragTicket(ticket.id); }}
                      onDragEnd={() => setDragTicket(null)}
                      onClick={() => openDetail(ticket)}
                      className={`bg-white rounded-xl border p-3 cursor-pointer hover:shadow-md hover:border-blue-300 transition-all ${dragTicket === ticket.id ? "opacity-50" : ""}`}
                    >
                      <div className="flex items-start justify-between gap-2 mb-1">
                        <p className="text-xs font-bold text-slate-800 line-clamp-2">{ticket.title}</p>
                      </div>
                      <div className="flex items-center gap-1 flex-wrap">
                        {ticket.priority && (
                          <span className={`text-[9px] font-bold px-1.5 py-0.5 rounded-full ${ticket.priority === "p0" ? "bg-rose-100 text-rose-700" : ticket.priority === "p1" ? "bg-amber-100 text-amber-700" : "bg-slate-100 text-slate-600"}`}>{ticket.priority.toUpperCase()}</span>
                        )}
                        {ticket.severity && (
                          <span className="text-[9px] px-1.5 py-0.5 rounded-full bg-slate-100 text-slate-500">{ticket.severity}</span>
                        )}
                        {ticket.task_origin && SOURCE_ICONS[ticket.task_origin] && (
                          <span className="ml-auto">{SOURCE_ICONS[ticket.task_origin]}</span>
                        )}
                      </div>
                      <div className="flex items-center gap-2 mt-2 text-[10px] text-slate-400">
                        {ticket.itil_incident_id && <span className="text-rose-400">ITIL</span>}
                        {ticket.run_title && <span className="truncate">{ticket.run_title}</span>}
                        {ticket.requester_name && <span>{ticket.requester_name}</span>}
                      </div>
                      {ticket.status === "unassigned" && (
                        <button
                          onClick={(e) => { e.stopPropagation(); autoAssign(ticket.id); }}
                          className="w-full mt-2 text-[10px] font-bold px-2 py-1.5 rounded-lg bg-violet-50 text-violet-600 hover:bg-violet-100 text-center"
                        >
                          Atribuir Automaticamente
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Ticket Detail Modal */}
      {detail && (
        <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/50 backdrop-blur-sm p-4 overflow-y-auto" onClick={e => { if (e.target === e.currentTarget) setDetail(null); }}>
          <div className="mt-8 mb-8 w-full max-w-4xl rounded-2xl border border-slate-200 bg-white shadow-2xl">
            {/* Header */}
            <div className="flex items-start justify-between gap-4 border-b px-6 py-4">
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2 flex-wrap mb-1">
                  <FileText className="h-4 w-4 text-slate-400 shrink-0" />
                  {detail.task_origin && SOURCE_ICONS[detail.task_origin] && detail.task_origin !== "platform_ai" && SOURCE_ICONS[detail.task_origin]}
                  {detail.itil_incident_id && <span className="rounded-full bg-rose-100 px-2 py-0.5 text-[10px] font-bold text-rose-600">ITIL</span>}
                  {detail.priority && <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-bold text-amber-700">{detail.priority.toUpperCase()}</span>}
                  {detail.severity && <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] text-slate-600">{detail.severity}</span>}
                  <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${COLUMNS.find(c => c.status === detail.status)?.badge || "bg-slate-100 text-slate-600"}`}>{COLUMNS.find(c => c.status === detail.status)?.label || detail.status}</span>
                </div>
                <h2 className="text-lg font-bold text-slate-900">{detail.title}</h2>
                <div className="mt-1 flex items-center gap-3 text-[10px] text-slate-400 flex-wrap">
                  {detail.requester_name && <span>Solicitante: {detail.requester_name}</span>}
                  {detail.source && <span>Origem: {detail.source}</span>}
                  {detail.created_at && <span>Criado: {fmt(detail.created_at)}</span>}
                  {detail.completed_at && <span>Finalizado: {fmt(detail.completed_at)}</span>}
                </div>
              </div>
              <button onClick={() => setDetail(null)} className="shrink-0 rounded-lg p-1.5 text-slate-400 hover:bg-slate-100"><X className="h-5 w-5" /></button>
              <button onClick={() => { if (confirm("Excluir este ticket?")) deleteTicket(detail.id); }} className="shrink-0 rounded-lg p-1.5 text-slate-400 hover:bg-red-100 hover:text-red-500"><Trash2 className="h-4 w-4" /></button>
            </div>

            {/* Body: 2 columns */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-0">
              {/* Left: Timeline + Output */}
              <div className="lg:col-span-2 border-r px-6 py-5 space-y-6">
                {detail.description && (
                  <div>
                    <p className="text-xs font-bold uppercase text-slate-400 mb-2">Descricao</p>
                    <p className="text-sm text-slate-600 bg-slate-50 rounded-xl p-4">{detail.description}</p>
                  </div>
                )}

                {/* Steps (sub-items) */}
                <div>
                  <p className="text-xs font-bold uppercase text-slate-400 mb-3">Passos ({steps.length})</p>
                  <div className="space-y-2">
                    {steps.map(step => {
                      const isPending = step.status === "pending";
                      const isRunning = step.status === "in_progress";
                      const isDone = step.status === "completed";
                      const isFailed = step.status === "failed";
                      return (
                        <div key={step.id} className={`rounded-xl border p-3 ${isRunning ? "border-blue-300 bg-blue-50" : isDone ? "border-green-200 bg-green-50" : isFailed ? "border-red-200 bg-red-50" : "border-slate-200 bg-white"}`}>
                          <div className="flex items-center justify-between mb-2">
                            <div className="flex items-center gap-2">
                              {isPending && <Circle size={14} className="text-slate-400" />}
                              {isRunning && <Loader2 size={14} className="text-blue-500 animate-spin" />}
                              {isDone && <CheckCircle size={14} className="text-green-500" />}
                              {isFailed && <XCircle size={14} className="text-red-500" />}
                              <span className="text-xs font-bold text-slate-700">{step.title}</span>
                            </div>
                            <div className="flex items-center gap-1">
                              {isPending && (
                                <button onClick={() => updateStep(step.id, "in_progress")} className="p-1 rounded hover:bg-blue-100 text-blue-500" title="Iniciar"><Play size={12} /></button>
                              )}
                              {isRunning && (
                                <>
                                  <button onClick={() => updateStep(step.id, "completed")} className="p-1 rounded hover:bg-green-100 text-green-500" title="Concluir"><CheckCircle size={12} /></button>
                                  <button onClick={() => updateStep(step.id, "failed")} className="p-1 rounded hover:bg-red-100 text-red-500" title="Falhou"><XCircle size={12} /></button>
                                </>
                              )}
                            </div>
                          </div>
                          {step.description && <p className="text-[10px] text-slate-500 mb-1">{step.description}</p>}
                          {step.output && <p className="text-[10px] text-slate-600 bg-white rounded-lg p-2 mt-1 whitespace-pre-wrap line-clamp-3">{step.output.slice(0, 300)}</p>}
                          {step.error && <p className="text-[10px] text-red-600 bg-red-100 rounded-lg p-2 mt-1">{step.error.slice(0, 200)}</p>}
                          {step.completed_at && <p className="text-[9px] text-slate-400 mt-1">{step.status === "failed" ? "Falhou" : "Concluido"}: {fmt(step.completed_at)}</p>}
                        </div>
                      );
                    })}
                    {detail.status !== "completed" && (
                      <div className="space-y-2 mt-2">
                        <input
                          type="text" placeholder="Novo passo..." value={newStepTitle}
                          onChange={e => setNewStepTitle(e.target.value)}
                          onKeyDown={e => e.key === "Enter" && addStep()}
                          className="w-full bg-white border border-slate-200 rounded-lg px-3 py-2 text-xs focus:border-blue-400 outline-none"
                        />
                        <input
                          type="text" placeholder="Descricao (opcional)" value={stepDesc}
                          onChange={e => setStepDesc(e.target.value)}
                          className="w-full bg-white border border-slate-200 rounded-lg px-3 py-2 text-xs focus:border-blue-400 outline-none"
                        />
                        <button onClick={addStep} className="w-full bg-blue-500 text-white px-3 py-2 rounded-lg text-xs font-bold hover:bg-blue-400 flex items-center justify-center gap-1">
                          <Plus size={14} /> Adicionar Passo
                        </button>
                      </div>
                    )}
                  </div>
                </div>

                {detail.evidence_log && detail.evidence_log.length > 0 && (
                  <div>
                    <p className="text-xs font-bold uppercase text-slate-400 mb-3">Linha do Tempo (Evidencias)</p>
                    <div className="space-y-3">
                      {detail.evidence_log.map((entry: EvidenceEntry, i: number) => (
                        <div key={i} className="flex gap-3 border-l-2 border-slate-200 pl-4 py-1">
                          <div className="flex-1">
                            <div className="flex items-center gap-2 mb-1">
                              <span className="text-[9px] font-bold uppercase px-2 py-0.5 rounded-full bg-slate-100 text-slate-600">{entry.step}</span>
                              {entry.author && <span className="text-[10px] text-slate-400">{entry.author}</span>}
                              {entry.author_type === "agent" && <Bot className="h-3 w-3 text-purple-400" />}
                              {entry.author_type === "system" && <Server className="h-3 w-3 text-slate-400" />}
                            </div>
                            <p className="text-sm text-slate-600 whitespace-pre-wrap">{entry.content}</p>
                            <p className="text-[10px] text-slate-400 mt-0.5">{fmt(entry.timestamp)}</p>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {detail.output && (
                  <div>
                    <p className="text-xs font-bold uppercase text-slate-400 mb-2">Output</p>
                    <div className="rounded-xl border border-slate-200 bg-white p-4">
                      <MarkdownView content={detail.output} />
                    </div>
                  </div>
                )}
              </div>

              {/* Right: Actions + Meta */}
              <div className="px-6 py-5 space-y-4">
                <div>
                  <p className="text-xs font-bold uppercase text-slate-400 mb-2">Acoes</p>
                  <div className="space-y-2">
                    {detail.status === "unassigned" && (
                      <button onClick={() => { const n = prompt("Seu nome:"); if (n) claimTicket(detail.id, n); }} className="w-full text-left px-3 py-2 rounded-xl bg-blue-50 text-blue-700 text-xs font-bold hover:bg-blue-100">
                        Assumir Ticket
                      </button>
                    )}
                    {["assigned", "analyzing"].includes(detail.status) && (
                      <button onClick={() => { const o = prompt("Nota de transicao:"); moveTicket(detail.id, "in_progress"); }} className="w-full text-left px-3 py-2 rounded-xl bg-amber-50 text-amber-700 text-xs font-bold hover:bg-amber-100">
                        Iniciar Execucao
                      </button>
                    )}
                    {detail.status === "in_progress" && (
                      <>
                        <button onClick={() => moveTicket(detail.id, "review")} className="w-full text-left px-3 py-2 rounded-xl bg-orange-50 text-orange-700 text-xs font-bold hover:bg-orange-100">
                          Enviar para Revisao
                        </button>
                        <button onClick={() => moveTicket(detail.id, "completed")} className="w-full text-left px-3 py-2 rounded-xl bg-green-50 text-green-700 text-xs font-bold hover:bg-green-100">
                          Finalizar
                        </button>
                      </>
                    )}
                    {detail.status === "review" && (
                      <button onClick={() => moveTicket(detail.id, "completed")} className="w-full text-left px-3 py-2 rounded-xl bg-green-50 text-green-700 text-xs font-bold hover:bg-green-100">
                        Aprovar e Finalizar
                      </button>
                    )}
                    {detail.status === "completed" && (
                      <p className="text-xs text-green-600 flex items-center gap-1"><CheckCircle size={12} /> Finalizado em {detail.completed_at ? fmt(detail.completed_at) : "N/A"}</p>
                    )}
                  </div>
                </div>

                <div className="border-t pt-4">
                  <p className="text-xs font-bold uppercase text-slate-400 mb-2">Metadados</p>
                  <div className="space-y-1 text-[10px] text-slate-500">
                    <div className="flex justify-between"><span>ID:</span><span className="font-mono">{detail.id.slice(0, 8)}...</span></div>
                    <div className="flex justify-between"><span>Tipo:</span><span>{detail.task_type}</span></div>
                    <div className="flex justify-between"><span>Origem:</span><span>{detail.task_origin}</span></div>
                    {detail.itil_incident_id && <div className="flex justify-between"><span>ITIL:</span><span className="font-mono text-rose-400">{detail.itil_incident_id.slice(0, 8)}...</span></div>}
                    {detail.run_title && <div className="flex justify-between"><span>Pipeline:</span><span>{detail.run_title}</span></div>}
                    {detail.stage_label && <div className="flex justify-between"><span>Etapa:</span><span>{detail.stage_label}</span></div>}
                    {detail.assigned_agent_id && <div className="flex justify-between"><span>Agente:</span><span className="font-mono">{detail.assigned_agent_id.slice(0, 8)}...</span></div>}
                    {detail.human_assignee && <div className="flex justify-between"><span>Assignee:</span><span>{detail.human_assignee}</span></div>}
                    <div className="flex justify-between"><span>Evidencias:</span><span>{(detail.evidence_log || []).length}</span></div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Auto Assign Loading Modal */}
      {autoAssigning && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm">
          <div className="bg-white rounded-2xl border border-slate-200 p-8 w-full max-w-sm shadow-2xl text-center">
            <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-violet-500 mx-auto mb-4"></div>
            <p className="text-sm font-bold text-slate-700">{LOADING_PHRASES[phraseIdx]}</p>
            <p className="text-[10px] text-slate-400 mt-2">Atribuindo ticket automaticamente...</p>
          </div>
        </div>
      )}

      {/* Create Ticket Modal */}
      {showCreate && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm" onClick={e => { if (e.target === e.currentTarget) setShowCreate(false); }}>
          <div className="bg-white rounded-2xl border border-slate-200 p-6 w-full max-w-md shadow-2xl">
            <h3 className="text-lg font-bold text-slate-900 mb-4">Novo Ticket</h3>
            <div className="space-y-3">
              <input type="text" placeholder="Titulo" value={createTitle} onChange={e => setCreateTitle(e.target.value)} className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm" />
              <textarea placeholder="Descricao" value={createDesc} onChange={e => setCreateDesc(e.target.value)} className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm h-20" />
            </div>
            <div className="flex gap-2 mt-4">
              <button onClick={createTicket} className="flex-1 bg-slate-900 text-white py-2 rounded-xl text-sm font-bold">Criar</button>
              <button onClick={() => setShowCreate(false)} className="flex-1 bg-slate-100 text-slate-700 py-2 rounded-xl text-sm font-bold">Cancelar</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
