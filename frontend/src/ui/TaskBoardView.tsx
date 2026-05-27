import {
  Bot,
  FileText,
  Kanban,
  Plus,
  RefreshCw,
  User,
  X,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";

import {
  STAGE_LABELS,
  pipelineApi,
  type PipelineRun,
  type TaskBoardItem,
  type TaskStatus,
  type EvidenceEntry,
} from "../services/pipeline";
import { MarkdownView } from "./MarkdownRenderer";

const BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

// ── constants ─────────────────────────────────────────────────────────────────

const COLUMNS: { status: TaskStatus; label: string; bg: string; badge: string }[] = [
  { status: "unassigned",  label: "Sem Atribuicao",  bg: "bg-slate-50",   badge: "bg-slate-100 text-slate-700" },
  { status: "assigned",    label: "Atribuido",       bg: "bg-blue-50",    badge: "bg-blue-100 text-blue-700" },
  { status: "analyzing",   label: "Analisando",      bg: "bg-purple-50",  badge: "bg-purple-100 text-purple-700" },
  { status: "in_progress", label: "Executando",      bg: "bg-amber-50",   badge: "bg-amber-100 text-amber-700" },
  { status: "review",      label: "Em Revisao",      bg: "bg-orange-50",  badge: "bg-orange-100 text-orange-700" },
  { status: "completed",   label: "Finalizado",      bg: "bg-green-50",   badge: "bg-green-100 text-green-700" },
  { status: "failed",      label: "Falhou",          bg: "bg-red-50",     badge: "bg-red-100 text-red-700" },
];

function fmt(iso: string) {
  return new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
}

// ── EvidenceModal ─────────────────────────────────────────────────────────────

function EvidenceModal({ task, onClose }: { task: TaskBoardItem; onClose: () => void }) {
  const statusCol = COLUMNS.find((c) => c.status === task.status);

  useEffect(() => {
    function onKey(e: KeyboardEvent) { if (e.key === "Escape") onClose(); }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/50 backdrop-blur-sm p-4 overflow-y-auto">
      <div className="mt-8 mb-8 w-full max-w-3xl rounded-2xl border border-line bg-white shadow-2xl">
        {/* Header */}
        <div className="flex items-start justify-between gap-4 border-b border-line px-6 py-4">
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 flex-wrap mb-1">
              <FileText className="h-4 w-4 text-slate-400 shrink-0" />
              <span className="text-xs font-semibold uppercase tracking-wide text-slate-400">Evidência da Task</span>
              {task.task_origin === "platform_ai" && (
                <span className="rounded-full bg-violet-100 px-2 py-0.5 text-xs font-medium text-violet-600">Platform AI</span>
              )}
              {statusCol && (
                <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${statusCol.badge}`}>{statusCol.label}</span>
              )}
            </div>
            <h2 className="text-lg font-bold text-slate-900 leading-snug">{task.title}</h2>
            <div className="mt-1 flex items-center gap-3 text-xs text-slate-400 flex-wrap">
              <span>{task.run_title}</span>
              <span>·</span>
              <span>{task.stage_label || task.stage_type}</span>
              <span>·</span>
              <span className="rounded bg-slate-100 px-1.5 py-0.5">{task.task_type}</span>
              {task.assigned_agent_id && (
                <>
                  <span>·</span>
                  <span className="flex items-center gap-1">
                    <Bot className="h-3 w-3" />
                    {task.assigned_agent_id.slice(0, 8)}
                  </span>
                </>
              )}
              {task.completed_at && (
                <>
                  <span>·</span>
                  <span>Concluído: {fmt(task.completed_at)}</span>
                </>
              )}
            </div>
          </div>
          <button
            onClick={onClose}
            className="shrink-0 rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 transition"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Description */}
        {task.description && (
          <div className="border-b border-line px-6 py-3 bg-slate-50">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-400 mb-1">Descrição da Task</p>
            <p className="text-sm text-slate-600">{task.description}</p>
          </div>
        )}

        {/* Evidence body */}
        <div className="px-6 py-5">
          {task.evidence_log && task.evidence_log.length > 0 && (
            <div className="mb-6">
              <p className="mb-3 text-xs font-semibold uppercase tracking-wide text-slate-400">Linha do Tempo</p>
              <div className="space-y-3">
                {task.evidence_log.map((entry: EvidenceEntry, i: number) => (
                  <div key={i} className="flex gap-3 border-l-2 border-slate-200 pl-4 py-1">
                    <div className="flex-1">
                      <div className="flex items-center gap-2 mb-1">
                        <span className="text-[10px] font-bold uppercase px-2 py-0.5 rounded-full bg-slate-100 text-slate-600">
                          {entry.step}
                        </span>
                        {entry.author && (
                          <span className="text-[10px] text-slate-400">{entry.author}</span>
                        )}
                        {entry.author_type === "agent" && (
                          <Bot className="h-3 w-3 text-purple-400" />
                        )}
                      </div>
                      <p className="text-sm text-slate-600">{entry.content}</p>
                      <p className="text-[10px] text-slate-400 mt-0.5">{fmt(entry.timestamp)}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
          {task.output ? (
            <>
              <p className="mb-3 text-xs font-semibold uppercase tracking-wide text-slate-400">Output do Agente</p>
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-inner">
                <MarkdownView content={task.output} />
              </div>
            </>
          ) : task.error ? (
            <div className="rounded-lg bg-red-50 border border-red-200 p-4">
              <p className="text-xs font-semibold text-red-600 mb-1">Erro na execucao</p>
              <p className="text-sm text-red-700 font-mono whitespace-pre-wrap">{task.error}</p>
            </div>
          ) : !task.evidence_log?.length ? (
            <p className="text-sm text-slate-400 italic">Nenhuma evidencia registrada ainda.</p>
          ) : null}
        </div>
      </div>
    </div>
  );
}

// ── CreateTaskModal ───────────────────────────────────────────────────────────

interface CreateTaskModalProps {
  runs: PipelineRun[];
  onCreated: () => void;
  onClose: () => void;
}

function CreateTaskModal({ runs, onCreated, onClose }: CreateTaskModalProps) {
  const [runId, setRunId] = useState(runs[0]?.id ?? "");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [taskType, setTaskType] = useState("feature");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSave() {
    if (!title.trim() || !runId) { setError("Título e pipeline são obrigatórios"); return; }
    setSaving(true);
    setError(null);
    try {
      const stages = await pipelineApi.stages(runId);
      const active = stages.find((s) => s.status === "running") ?? stages[0];
      if (!active) { setError("Nenhuma etapa ativa neste pipeline."); setSaving(false); return; }
      const res = await fetch(`${BASE}/api/pipelines/${runId}/stages/${active.id}/tasks`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: title.trim(), description: description.trim(), task_type: taskType }),
      });
      if (!res.ok) throw new Error(await res.text());
      onCreated();
      onClose();
    } catch (e) {
      setError(String(e));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
      <div className="w-[440px] rounded-xl border border-line bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-line px-5 py-4">
          <h3 className="font-semibold text-sm">Nova Task</h3>
          <button onClick={onClose} className="rounded p-1 hover:bg-slate-100 text-slate-400"><X className="h-4 w-4" /></button>
        </div>
        <div className="flex flex-col gap-3 p-5">
          {error && <p className="text-xs text-red-600 rounded bg-red-50 px-3 py-2">{error}</p>}
          <label className="flex flex-col gap-1 text-xs font-medium text-slate-600">
            Pipeline *
            <select value={runId} onChange={(e) => setRunId(e.target.value)} className="rounded border border-line px-2 py-1.5 text-sm focus:outline-none focus:ring-1 focus:ring-blue-300">
              {runs.map((r) => <option key={r.id} value={r.id}>{r.title}</option>)}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-xs font-medium text-slate-600">
            Título *
            <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Descreva a task..." className="rounded border border-line px-2 py-1.5 text-sm focus:outline-none focus:ring-1 focus:ring-blue-300" />
          </label>
          <label className="flex flex-col gap-1 text-xs font-medium text-slate-600">
            Descrição
            <textarea value={description} onChange={(e) => setDescription(e.target.value)} rows={2} className="rounded border border-line px-2 py-1.5 text-sm resize-none focus:outline-none focus:ring-1 focus:ring-blue-300" />
          </label>
          <label className="flex flex-col gap-1 text-xs font-medium text-slate-600">
            Tipo
            <select value={taskType} onChange={(e) => setTaskType(e.target.value)} className="rounded border border-line px-2 py-1.5 text-sm focus:outline-none focus:ring-1 focus:ring-blue-300">
              {["feature","test","review","deploy","fix"].map((t) => <option key={t} value={t}>{t}</option>)}
            </select>
          </label>
          <div className="flex justify-end gap-2 pt-1">
            <button onClick={onClose} className="rounded px-3 py-1.5 text-sm text-slate-600 hover:bg-slate-100">Cancelar</button>
            <button onClick={handleSave} disabled={saving} className="rounded bg-blue-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50">
              {saving ? "Criando..." : "Criar"}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

// ── TaskCard ──────────────────────────────────────────────────────────────────

interface TaskCardProps {
  task: TaskBoardItem;
  currentUser: string;
  onMove: (taskId: string, status: TaskStatus, output?: string) => void;
  onViewEvidence: (task: TaskBoardItem) => void;
  dragging: boolean;
  onDragStart: (e: React.DragEvent, taskId: string) => void;
}

function BoardCard({ task, currentUser, onMove, onViewEvidence, dragging, onDragStart }: TaskCardProps) {
  const [expanded, setExpanded] = useState(false);
  const [output, setOutput] = useState("");
  const [showMoveMenu, setShowMoveMenu] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function handleClick(e: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) setShowMoveMenu(false);
    }
    document.addEventListener("mousedown", handleClick);
    return () => document.removeEventListener("mousedown", handleClick);
  }, []);

  function handleMoveToStatus(status: TaskStatus) {
    setShowMoveMenu(false);
    if (status === "claimed" && !task.assigned_agent_id) {
      onMove(task.id, "claimed");
    } else if (status === "done" || status === "review") {
      setExpanded(true);
      onMove(task.id, status, output);
    } else {
      onMove(task.id, status);
    }
  }

  // First ~120 chars of output for the card preview
  const outputSnippet = task.output
    ? task.output.replace(/#+\s/g, "").replace(/\*\*/g, "").slice(0, 120)
    : null;

  return (
    <div
      draggable
      onDragStart={(e) => onDragStart(e, task.id)}
      className={[
        "rounded-lg border border-line bg-white p-3 shadow-sm cursor-grab active:cursor-grabbing select-none transition",
        dragging ? "opacity-40" : "hover:shadow-md",
      ].join(" ")}
    >
      <div className="flex items-start gap-2">
        <div className="flex-1 min-w-0" onClick={() => setExpanded((v) => !v)}>
          <p className="text-sm font-medium leading-snug">{task.title}</p>
          <p className="mt-0.5 text-xs text-blue-600 font-medium truncate">{task.run_title}</p>
          <p className="text-xs text-slate-400">{task.stage_label || STAGE_LABELS[task.stage_type] || task.stage_type}</p>

          <div className="mt-1.5 flex items-center gap-1.5 flex-wrap">
            <span className="rounded bg-slate-100 px-1.5 py-0.5 text-xs text-slate-500">{task.task_type}</span>
            {task.task_origin === "platform_ai" && (
              <span className="rounded bg-violet-100 px-1.5 py-0.5 text-xs text-violet-600 font-medium">Platform AI</span>
            )}
            {task.assigned_agent_id ? (
              <span className="flex items-center gap-1 text-xs text-slate-500">
                <Bot className="h-3 w-3" />
                <span className="font-mono">{task.assigned_agent_id.slice(0, 8)}</span>
              </span>
            ) : task.human_assignee ? (
              <span className="flex items-center gap-1 text-xs text-slate-500">
                <User className="h-3 w-3" /> {task.human_assignee}
              </span>
            ) : (
              <span className="text-xs text-slate-300 italic">livre</span>
            )}
          </div>

          {/* Evidence snippet preview */}
          {outputSnippet && (
            <p className="mt-2 text-xs text-slate-500 leading-relaxed line-clamp-2 italic">
              {outputSnippet}{task.output && task.output.length > 120 ? "…" : ""}
            </p>
          )}
        </div>

        {/* Move menu */}
        <div className="relative shrink-0" ref={menuRef}>
          <button
            onClick={(e) => { e.stopPropagation(); setShowMoveMenu((v) => !v); }}
            className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700 text-xs font-bold"
            title="Mover para..."
          >
            ⋮
          </button>
          {showMoveMenu && (
            <div className="absolute right-0 top-6 z-20 w-36 rounded-lg border border-line bg-white shadow-lg py-1">
              {COLUMNS.map((col) => (
                <button
                  key={col.status}
                  onClick={() => handleMoveToStatus(col.status)}
                  disabled={col.status === task.status}
                  className={[
                    "w-full px-3 py-1.5 text-left text-xs hover:bg-slate-50 transition",
                    col.status === task.status ? "font-semibold text-slate-400 cursor-default" : "text-slate-700",
                  ].join(" ")}
                >
                  {col.label}
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* View evidence button */}
      {task.output && (
        <button
          onClick={(e) => { e.stopPropagation(); onViewEvidence(task); }}
          className="mt-2 flex w-full items-center justify-center gap-1 rounded border border-slate-200 bg-slate-50 px-2 py-1 text-xs font-medium text-slate-600 hover:bg-slate-100 hover:border-slate-300 transition"
        >
          <FileText className="h-3 w-3" />
          Ver evidência completa
        </button>
      )}

      {expanded && (
        <div className="mt-2 border-t border-line pt-2 flex flex-col gap-2">
          {task.description && <p className="text-xs text-slate-600">{task.description}</p>}
          {task.completed_at && <p className="text-xs text-slate-400">Concluído: {fmt(task.completed_at)}</p>}

          {task.status === "pending" && !task.assigned_agent_id && (
            <button
              onClick={() => onMove(task.id, "claimed")}
              className="w-full rounded bg-blue-600 px-2 py-1.5 text-xs font-medium text-white hover:bg-blue-700"
            >
              Assumir como {currentUser || "eu"}
            </button>
          )}

          {(task.status === "claimed" || task.status === "in_progress") && (
            <div className="flex flex-col gap-1.5">
              <textarea
                value={output}
                onChange={(e) => setOutput(e.target.value)}
                placeholder="Resultado / notas..."
                rows={2}
                className="w-full rounded border border-line px-2 py-1 text-xs resize-none focus:outline-none focus:ring-1 focus:ring-blue-300"
              />
              <div className="flex gap-1.5">
                <button onClick={() => onMove(task.id, "review", output)} className="flex-1 rounded bg-amber-600 px-2 py-1 text-xs font-medium text-white hover:bg-amber-700">
                  → Revisão
                </button>
                <button onClick={() => onMove(task.id, "done", output)} className="flex-1 rounded bg-green-600 px-2 py-1 text-xs font-medium text-white hover:bg-green-700">
                  ✓ Concluir
                </button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// ── TaskBoardView ─────────────────────────────────────────────────────────────

export default function TaskBoardView() {
  const [tasks, setTasks] = useState<TaskBoardItem[]>([]);
  const [runs, setRuns] = useState<PipelineRun[]>([]);
  const [loading, setLoading] = useState(true);
  const [currentUser, setCurrentUser] = useState("eu");
  const [filterRun, setFilterRun] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [draggingId, setDraggingId] = useState<string | null>(null);
  const [dragOverCol, setDragOverCol] = useState<TaskStatus | null>(null);
  const [evidenceTask, setEvidenceTask] = useState<TaskBoardItem | null>(null);
  const wsRef = useRef<WebSocket | null>(null);

  async function refresh() {
    setLoading(true);
    setError(null);
    try {
      const [items, pipelinesData] = await Promise.all([
        pipelineApi.allTasks(),
        pipelineApi.list(),
      ]);
      setTasks(items);
      setRuns(pipelinesData);
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();
    const apiBase = (import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000").replace(/^http/, "ws");
    const ws = new WebSocket(`${apiBase}/api/platform/chat/ws`);
    wsRef.current = ws;
    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data) as { type: string };
        if (["task_created", "task_updated", "task_completed", "pipeline_stage", "pipeline_created"].includes(data.type)) refresh();
      } catch { /* ignore */ }
    };
    return () => ws.close();
  }, []);

  async function handleMove(taskId: string, status: TaskStatus, output?: string) {
    try {
      if (status === "claimed") {
        const task = tasks.find((t) => t.id === taskId);
        if (!task?.assigned_agent_id) {
          await pipelineApi.claimTask(taskId, undefined, currentUser || "eu");
        } else {
          await pipelineApi.updateTaskStatus(taskId, status);
        }
      } else {
        await pipelineApi.updateTaskStatus(taskId, status, output);
      }
      setTasks((prev) => prev.map((t) => t.id === taskId ? { ...t, status, output: output ?? t.output } : t));
    } catch (e) {
      setError(String(e));
      refresh();
    }
  }

  function handleDragStart(e: React.DragEvent, taskId: string) {
    setDraggingId(taskId);
    e.dataTransfer.effectAllowed = "move";
    e.dataTransfer.setData("text/plain", taskId);
  }

  function handleDragOver(e: React.DragEvent, status: TaskStatus) {
    e.preventDefault();
    e.dataTransfer.dropEffect = "move";
    setDragOverCol(status);
  }

  function handleDrop(e: React.DragEvent, status: TaskStatus) {
    e.preventDefault();
    const taskId = e.dataTransfer.getData("text/plain");
    setDraggingId(null);
    setDragOverCol(null);
    if (taskId) handleMove(taskId, status);
  }

  function handleDragEnd() {
    setDraggingId(null);
    setDragOverCol(null);
  }

  const filtered = filterRun ? tasks.filter((t) => (t.run_id ?? "adhoc") === filterRun) : tasks;
  const runIds = Array.from(new Set(tasks.map((t) => t.run_id ?? "adhoc")));
  const runTitles: Record<string, string> = {};
  tasks.forEach((t) => { runTitles[t.run_id ?? "adhoc"] = t.run_title || "Ad-hoc"; });

  return (
    <div className="flex flex-col gap-4 h-full min-h-0">
      {/* toolbar */}
      <div className="flex items-center gap-3 flex-wrap">
        <div className="flex items-center gap-2">
          <Kanban className="h-4 w-4 text-slate-400" />
          <h3 className="text-sm font-semibold text-slate-700">Task Board</h3>
        </div>
        <div className="flex items-center gap-2 ml-auto flex-wrap">
          <label className="flex items-center gap-1.5 text-xs text-slate-500">
            <User className="h-3.5 w-3.5" />
            <input
              value={currentUser}
              onChange={(e) => setCurrentUser(e.target.value)}
              className="rounded border border-line px-2 py-1 text-xs w-24 focus:outline-none focus:ring-1 focus:ring-blue-300"
              placeholder="seu nome"
            />
          </label>
          <select
            value={filterRun}
            onChange={(e) => setFilterRun(e.target.value)}
            className="rounded border border-line px-2 py-1 text-xs text-slate-600 focus:outline-none focus:ring-1 focus:ring-blue-300"
          >
            <option value="">Todos os pipelines</option>
            {runIds.map((id) => (
              <option key={id} value={id}>{runTitles[id] ?? id.slice(0, 8)}</option>
            ))}
          </select>
          <button
            onClick={() => setShowCreate(true)}
            className="flex items-center gap-1 rounded bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700 transition"
          >
            <Plus className="h-3.5 w-3.5" /> Nova Task
          </button>
          <button onClick={refresh} className="p-1.5 rounded hover:bg-slate-100 text-slate-500" title="Atualizar">
            <RefreshCw className={["h-4 w-4", loading ? "animate-spin" : ""].join(" ")} />
          </button>
        </div>
      </div>

      {error && <p data-error-banner className="text-xs text-red-600 rounded bg-red-50 px-3 py-2 border border-red-200">{error}</p>}

      {/* kanban columns */}
      <div
        className="flex gap-3 overflow-x-auto pb-3 flex-1 min-h-0"
        onDragEnd={handleDragEnd}
      >
        {COLUMNS.map((col) => {
          const colTasks = filtered.filter((t) => t.status === col.status);
          const isOver = dragOverCol === col.status;
          return (
            <div
              key={col.status}
              className={[
                "flex flex-col gap-2 min-w-[220px] w-[220px] shrink-0 rounded-lg p-2 transition",
                col.bg,
                isOver ? "ring-2 ring-blue-300 ring-inset" : "",
              ].join(" ")}
              onDragOver={(e) => handleDragOver(e, col.status)}
              onDrop={(e) => handleDrop(e, col.status)}
              onDragLeave={() => setDragOverCol(null)}
            >
              <div className="flex items-center justify-between px-1">
                <span className={["rounded-full px-2 py-0.5 text-xs font-semibold", col.badge].join(" ")}>
                  {col.label}
                </span>
                <span className="text-xs text-slate-400 font-medium">{colTasks.length}</span>
              </div>

              <div className="flex flex-col gap-2 overflow-y-auto flex-1 min-h-[60px]">
                {colTasks.length === 0 ? (
                  <div className={["rounded-lg border-2 border-dashed p-3 text-center transition", isOver ? "border-blue-300 bg-blue-50/50" : "border-slate-200"].join(" ")}>
                    <p className="text-xs text-slate-300">Soltar aqui</p>
                  </div>
                ) : (
                  colTasks.map((task) => (
                    <BoardCard
                      key={task.id}
                      task={task}
                      currentUser={currentUser}
                      onMove={handleMove}
                      onViewEvidence={setEvidenceTask}
                      dragging={draggingId === task.id}
                      onDragStart={handleDragStart}
                    />
                  ))
                )}
              </div>
            </div>
          );
        })}
      </div>

      {showCreate && (
        <CreateTaskModal
          runs={runs}
          onCreated={refresh}
          onClose={() => setShowCreate(false)}
        />
      )}

      {evidenceTask && (
        <EvidenceModal
          task={evidenceTask}
          onClose={() => setEvidenceTask(null)}
        />
      )}
    </div>
  );
}
