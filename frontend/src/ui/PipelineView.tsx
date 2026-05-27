import {
  CheckCircle2,
  ChevronRight,
  Circle,
  Clock,
  GitMerge,
  Loader2,
  Play,
  RefreshCw,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  User,
  X,
  XCircle,
  Zap,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";

import {
  STAGE_LABELS,
  STAGE_TEAM_TYPE,
  pipelineApi,
  type PipelineRun,
  type PipelineStage,
  type PipelineTask,
  type TaskStatus,
} from "../services/pipeline";

const STAGE_ORDER = [
  "architecture",
  "arch_review",
  "sprint_planning",
  "development",
  "code_review",
  "qa",
  "devops",
  "itil_fix",
];

function sortedStages(stages: PipelineStage[]): PipelineStage[] {
  return [...stages].sort(
    (a, b) => STAGE_ORDER.indexOf(a.stage_type) - STAGE_ORDER.indexOf(b.stage_type)
  );
}

// ── helpers ──────────────────────────────────────────────────────────────────

const STATUS_BADGE: Record<string, string> = {
  pending: "bg-slate-100 text-slate-600",
  running: "bg-blue-100 text-blue-700",
  waiting_human: "bg-amber-100 text-amber-700",
  waiting_agent: "bg-purple-100 text-purple-700",
  completed: "bg-green-100 text-green-700",
  failed: "bg-red-100 text-red-700",
};

const STATUS_LABEL: Record<string, string> = {
  pending: "Pendente",
  running: "Em andamento",
  waiting_human: "Aguardando aprovação",
  waiting_agent: "Aguardando agente",
  completed: "Concluído",
  failed: "Falhou",
};

const TASK_STATUS_BADGE: Record<TaskStatus, string> = {
  unassigned: "bg-slate-100 text-slate-600",
  pending: "bg-slate-100 text-slate-600",
  assigned: "bg-blue-100 text-blue-700",
  claimed: "bg-blue-100 text-blue-700",
  analyzing: "bg-purple-100 text-purple-700",
  in_progress: "bg-purple-100 text-purple-700",
  review: "bg-amber-100 text-amber-700",
  done: "bg-green-100 text-green-700",
  completed: "bg-green-100 text-green-700",
  failed: "bg-red-100 text-red-700",
};

const TASK_STATUS_LABEL: Record<TaskStatus, string> = {
  unassigned: "Nao atribuido",
  pending: "Pendente",
  assigned: "Atribuida",
  claimed: "Assumida",
  analyzing: "Analisando",
  in_progress: "Executando",
  review: "Em revisao",
  done: "Concluida",
  completed: "Finalizado",
  failed: "Falhou",
};

function fmt(iso: string) {
  return new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
}

// ── StageIcon ─────────────────────────────────────────────────────────────────

function StageIcon({ status }: { status: string }) {
  if (status === "completed") return <CheckCircle2 className="h-5 w-5 text-green-500" />;
  if (status === "running") return <Loader2 className="h-5 w-5 animate-spin text-blue-500" />;
  if (status === "failed") return <XCircle className="h-5 w-5 text-red-500" />;
  return <Circle className="h-5 w-5 text-slate-300" />;
}

// ── StageStepper ──────────────────────────────────────────────────────────────

function StageStepper({ stages, currentStage }: { stages: PipelineStage[]; currentStage: string | null }) {
  const ordered = sortedStages(stages);
  return (
    <div className="flex items-center gap-0 overflow-x-auto pb-1">
      {ordered.map((stage, i) => {
        const isActive = stage.stage_type === currentStage;
        return (
          <div key={stage.id} className="flex items-center">
            <div
              className={[
                "flex flex-col items-center gap-1 px-2 py-1 rounded-md transition",
                isActive ? "bg-blue-50 ring-1 ring-blue-200" : "",
              ].join(" ")}
            >
              <StageIcon status={stage.status} />
              <span
                className={[
                  "text-xs font-medium whitespace-nowrap",
                  stage.status === "completed"
                    ? "text-green-600"
                    : stage.status === "running"
                    ? "text-blue-600"
                    : stage.status === "failed"
                    ? "text-red-600"
                    : "text-slate-400",
                ].join(" ")}
              >
                {STAGE_LABELS[stage.stage_type] ?? stage.stage_type}
              </span>
            </div>
            {i < ordered.length - 1 && (
              <ChevronRight className="h-4 w-4 flex-shrink-0 text-slate-300 mx-1" />
            )}
          </div>
        );
      })}
    </div>
  );
}

// ── TaskCard ──────────────────────────────────────────────────────────────────

function TaskCard({
  task,
  onClaim,
  onComplete,
}: {
  task: PipelineTask;
  onClaim: (taskId: string) => void;
  onComplete: (taskId: string, success: boolean) => void;
}) {
  const [output, setOutput] = useState("");
  const [showComplete, setShowComplete] = useState(false);

  return (
    <article className="rounded-lg border border-line bg-white p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="font-medium text-sm">{task.title}</span>
            <span
              className={[
                "rounded-full px-2 py-0.5 text-xs font-medium",
                TASK_STATUS_BADGE[task.status],
              ].join(" ")}
            >
              {TASK_STATUS_LABEL[task.status]}
            </span>
            <span className="rounded bg-slate-100 px-2 py-0.5 text-xs text-slate-500">
              {task.task_type}
            </span>
          </div>
          {task.description && (
            <p className="mt-1 text-xs text-slate-500">{task.description}</p>
          )}
          {task.assigned_agent_id && (
            <p className="mt-1 flex items-center gap-1 text-xs text-slate-500">
              <User className="h-3 w-3" />
              {task.assigned_agent_id}
            </p>
          )}
          {task.output && (
            <p className="mt-2 rounded bg-slate-50 p-2 text-xs text-slate-600 font-mono whitespace-pre-wrap">
              {task.output}
            </p>
          )}
        </div>
        <div className="flex flex-col gap-1 shrink-0">
          {task.status === "pending" && (
            <button
              onClick={() => onClaim(task.id)}
              className="flex items-center gap-1 rounded px-2 py-1 text-xs font-medium bg-blue-600 text-white hover:bg-blue-700 transition"
            >
              <Zap className="h-3 w-3" /> Assumir
            </button>
          )}
          {(task.status === "claimed" || task.status === "in_progress") && !showComplete && (
            <button
              onClick={() => setShowComplete(true)}
              className="flex items-center gap-1 rounded px-2 py-1 text-xs font-medium bg-slate-700 text-white hover:bg-slate-800 transition"
            >
              Concluir
            </button>
          )}
        </div>
      </div>

      {showComplete && (
        <div className="mt-3 border-t border-line pt-3">
          <textarea
            value={output}
            onChange={(e) => setOutput(e.target.value)}
            placeholder="Resultado / observações..."
            rows={2}
            className="w-full rounded border border-line px-2 py-1 text-xs resize-none focus:outline-none focus:ring-1 focus:ring-blue-300"
          />
          <div className="mt-2 flex gap-2">
            <button
              onClick={() => { onComplete(task.id, true); setShowComplete(false); }}
              className="flex items-center gap-1 rounded px-3 py-1 text-xs font-medium bg-green-600 text-white hover:bg-green-700"
            >
              <ThumbsUp className="h-3 w-3" /> Sucesso
            </button>
            <button
              onClick={() => { onComplete(task.id, false); setShowComplete(false); }}
              className="flex items-center gap-1 rounded px-3 py-1 text-xs font-medium bg-red-600 text-white hover:bg-red-700"
            >
              <ThumbsDown className="h-3 w-3" /> Falhou
            </button>
            <button
              onClick={() => setShowComplete(false)}
              className="ml-auto text-xs text-slate-500 hover:text-slate-700"
            >
              Cancelar
            </button>
          </div>
        </div>
      )}
    </article>
  );
}

// ── ApprovalModal ─────────────────────────────────────────────────────────────

function ApprovalModal({
  stageName,
  resultSummary,
  approved,
  onConfirm,
  onCancel,
  loading,
}: {
  stageName: string;
  resultSummary: string | null;
  approved: boolean;
  onConfirm: (summary: string) => void;
  onCancel: () => void;
  loading: boolean;
}) {
  const [summary, setSummary] = useState("");
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
      <div className="w-[520px] max-h-[80vh] overflow-y-auto rounded-xl border border-line bg-white shadow-2xl">
        <div className={[
          "flex items-center justify-between px-5 py-4 border-b border-line",
          approved ? "bg-green-50" : "bg-red-50",
        ].join(" ")}>
          <div className="flex items-center gap-2">
            {approved
              ? <ThumbsUp className="h-5 w-5 text-green-600" />
              : <ThumbsDown className="h-5 w-5 text-red-600" />}
            <h3 className={["font-semibold", approved ? "text-green-800" : "text-red-800"].join(" ")}>
              {approved ? "Aprovar etapa" : "Reprovar etapa"}: {stageName}
            </h3>
          </div>
          <button onClick={onCancel} className="rounded p-1 hover:bg-white/60 text-slate-400">
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="p-5 flex flex-col gap-4">
          {resultSummary && (
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-400 mb-1">Resultado dos agentes</p>
              <div className="rounded border border-line bg-slate-50 p-3 text-xs text-slate-700 whitespace-pre-wrap max-h-48 overflow-y-auto">
                {resultSummary}
              </div>
            </div>
          )}
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-400 mb-1">
              {approved ? "Observações sobre a aprovação (opcional)" : "Motivo da reprovação (opcional)"}
            </p>
            <textarea
              value={summary}
              onChange={(e) => setSummary(e.target.value)}
              placeholder={approved ? "Aprovado. Pode avançar..." : "O que precisa ser corrigido..."}
              rows={3}
              className="w-full rounded border border-line px-3 py-2 text-sm resize-none focus:outline-none focus:ring-1 focus:ring-blue-300"
            />
          </div>
          <div className="flex gap-2 justify-end">
            <button onClick={onCancel} className="rounded px-4 py-2 text-sm text-slate-600 hover:bg-slate-100">
              Cancelar
            </button>
            <button
              disabled={loading}
              onClick={() => onConfirm(summary)}
              className={[
                "flex items-center gap-2 rounded px-5 py-2 text-sm font-semibold text-white disabled:opacity-50 transition",
                approved ? "bg-green-600 hover:bg-green-700" : "bg-red-600 hover:bg-red-700",
              ].join(" ")}
            >
              {loading && <Loader2 className="h-4 w-4 animate-spin" />}
              {approved ? "Confirmar aprovação" : "Confirmar reprovação"}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

// ── ApprovalPanel (inline trigger) ────────────────────────────────────────────

function ApprovalPanel({
  run,
  onAdvance,
  loading,
}: {
  run: PipelineRun;
  onAdvance: (summary: string, approved: boolean) => void;
  loading: boolean;
}) {
  const [modal, setModal] = useState<"approve" | "reject" | null>(null);
  const active = run.stages.find((s) => s.stage_type === run.current_stage);

  if (!active || (run.status !== "running" && run.status !== "waiting_human")) return null;

  return (
    <>
      <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
        <p className="text-sm font-semibold text-amber-800 mb-2">
          Aguardando revisão humana — {STAGE_LABELS[active.stage_type] ?? active.stage_type}
        </p>
        {active.result_summary ? (
          <p className="mb-3 text-xs text-slate-600 bg-white rounded p-2 border border-line line-clamp-3">
            {active.result_summary}
          </p>
        ) : (
          <p className="mb-3 text-xs text-slate-500 italic">Sem resultado dos agentes ainda.</p>
        )}
        <div className="flex gap-2">
          <button
            disabled={loading}
            onClick={() => setModal("approve")}
            className="flex items-center gap-2 rounded-md px-4 py-2 text-sm font-medium bg-green-600 text-white hover:bg-green-700 disabled:opacity-50 transition"
          >
            <ThumbsUp className="h-4 w-4" /> Aprovar e avançar
          </button>
          <button
            disabled={loading}
            onClick={() => setModal("reject")}
            className="flex items-center gap-2 rounded-md px-4 py-2 text-sm font-medium bg-red-600 text-white hover:bg-red-700 disabled:opacity-50 transition"
          >
            <ThumbsDown className="h-4 w-4" /> Reprovar
          </button>
        </div>
      </div>

      {modal && (
        <ApprovalModal
          stageName={STAGE_LABELS[active.stage_type] ?? active.stage_type}
          resultSummary={active.result_summary ?? null}
          approved={modal === "approve"}
          loading={loading}
          onConfirm={(summary) => {
            setModal(null);
            onAdvance(summary, modal === "approve");
          }}
          onCancel={() => setModal(null)}
        />
      )}
    </>
  );
}

// ── PipelineDetail ────────────────────────────────────────────────────────────

function PipelineDetail({
  run,
  onRefresh,
}: {
  run: PipelineRun;
  onRefresh: (updated: PipelineRun) => void;
}) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const orderedStages = sortedStages(run.stages);
  const activeStage = run.stages.find((s) => s.stage_type === run.current_stage);

  async function handleAdvance(summary: string, approved: boolean) {
    setLoading(true);
    setError(null);
    try {
      const updated = await pipelineApi.advance(run.id, summary, approved);
      onRefresh(updated);
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  }

  async function handleStart() {
    setLoading(true);
    setError(null);
    try {
      const updated = await pipelineApi.start(run.id);
      onRefresh(updated);
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  }

  async function handleClaim(taskId: string) {
    const agentId = prompt("ID do agente que vai assumir a task:");
    if (!agentId) return;
    try {
      await pipelineApi.claimTask(taskId, agentId);
      const updated = await pipelineApi.get(run.id);
      onRefresh(updated);
    } catch (e) {
      setError(String(e));
    }
  }

  async function handleComplete(taskId: string, success: boolean) {
    try {
      await pipelineApi.completeTask(taskId, "", success);
      const updated = await pipelineApi.get(run.id);
      onRefresh(updated);
    } catch (e) {
      setError(String(e));
    }
  }

  async function handleGenerateTasks() {
    setLoading(true);
    setError(null);
    try {
      await pipelineApi.generateTasks(run.id);
      const updated = await pipelineApi.get(run.id);
      onRefresh(updated);
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex flex-col gap-5 min-w-0">
      {/* Header */}
      <div className="rounded-lg border border-line bg-white p-5">
        <div className="flex items-start justify-between gap-4 flex-wrap">
          <div>
            <h3 className="text-lg font-semibold">{run.title}</h3>
            {run.description && run.description !== run.title && (
              <p className="text-sm text-slate-500 mt-0.5">{run.description}</p>
            )}
            <p className="text-xs text-slate-400 mt-1">Criado {fmt(run.created_at)}</p>
          </div>
          <div className="flex items-center gap-2 flex-wrap">
            <span
              className={[
                "rounded-full px-3 py-1 text-xs font-semibold",
                STATUS_BADGE[run.status] ?? "bg-slate-100 text-slate-600",
              ].join(" ")}
            >
              {STATUS_LABEL[run.status] ?? run.status}
            </span>
            {run.status === "pending" && (
              <button
                disabled={loading}
                onClick={handleStart}
                className="flex items-center gap-1 rounded-md px-3 py-1 text-xs font-medium bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-50"
              >
                <Play className="h-3 w-3" /> Iniciar
              </button>
            )}
          </div>
        </div>

        {/* Stepper */}
        {run.stages.length > 0 && (
          <div className="mt-4 pt-4 border-t border-line">
            <StageStepper stages={run.stages} currentStage={run.current_stage} />
          </div>
        )}
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* Active stage info */}
      {activeStage && (
        <div className="rounded-lg border border-line bg-white p-5">
          <div className="flex items-center justify-between mb-3">
            <div>
              <p className="text-xs font-medium uppercase tracking-wide text-slate-400">Etapa atual</p>
              <h4 className="font-semibold mt-0.5">
                {STAGE_LABELS[activeStage.stage_type] ?? activeStage.stage_type}
              </h4>
              {STAGE_TEAM_TYPE[activeStage.stage_type] && (
                <p className="text-xs text-slate-500 mt-0.5">
                  Time responsável: <span className="font-medium capitalize">{STAGE_TEAM_TYPE[activeStage.stage_type]}</span>
                </p>
              )}
            </div>
            {activeStage.completed_at && (
              <p className="text-xs text-slate-400">
                <Clock className="h-3 w-3 inline mr-1" />
                {fmt(activeStage.completed_at)}
              </p>
            )}
          </div>

          {activeStage.result_summary && (
            <div className="mb-4 rounded bg-slate-50 p-3 text-sm text-slate-700 whitespace-pre-wrap border border-line">
              {activeStage.result_summary}
            </div>
          )}

          {/* Tasks */}
          {activeStage.tasks.length > 0 ? (
            <div className="flex flex-col gap-3">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                Tasks ({activeStage.tasks.length})
              </p>
              {activeStage.tasks.map((task) => (
                <TaskCard
                  key={task.id}
                  task={task}
                  onClaim={handleClaim}
                  onComplete={handleComplete}
                />
              ))}
            </div>
          ) : (
            <div className="flex items-center justify-between">
              <p className="text-sm text-slate-400 italic">Nenhuma task nesta etapa ainda.</p>
              <button
                disabled={loading}
                onClick={handleGenerateTasks}
                className="flex items-center gap-1.5 rounded bg-purple-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-purple-700 disabled:opacity-50 transition"
              >
                <Sparkles className="h-3 w-3" /> Gerar Tasks (IA)
              </button>
            </div>
          )}
        </div>
      )}

      {/* Approval panel */}
      <ApprovalPanel run={run} onAdvance={handleAdvance} loading={loading} />

      {/* Accumulated context */}
      {run.accumulated_context && (
        <details className="rounded-lg border border-line bg-white">
          <summary className="cursor-pointer px-5 py-3 text-sm font-medium text-slate-600 hover:text-slate-900">
            Contexto acumulado
          </summary>
          <div className="border-t border-line px-5 py-4 text-xs text-slate-600 whitespace-pre-wrap font-mono">
            {run.accumulated_context}
          </div>
        </details>
      )}

      {/* All stages */}
      <div className="rounded-lg border border-line bg-white">
        <div className="px-5 py-3 border-b border-line">
          <p className="text-sm font-semibold text-slate-700">Todas as etapas</p>
        </div>
        <div className="divide-y divide-line">
          {orderedStages.map((stage) => (
            <div key={stage.id} className="px-5 py-3 flex items-center gap-4">
              <StageIcon status={stage.status} />
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium">
                  {STAGE_LABELS[stage.stage_type] ?? stage.stage_type}
                </p>
                {stage.result_summary && (
                  <p className="text-xs text-slate-500 truncate">{stage.result_summary}</p>
                )}
              </div>
              <div className="flex items-center gap-2 shrink-0">
                {stage.tasks.length > 0 && (
                  <span className="text-xs text-slate-400">{stage.tasks.length} task(s)</span>
                )}
                <span
                  className={[
                    "rounded-full px-2 py-0.5 text-xs font-medium",
                    STATUS_BADGE[stage.status] ?? "bg-slate-100 text-slate-600",
                  ].join(" ")}
                >
                  {STATUS_LABEL[stage.status] ?? stage.status}
                </span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

// ── PipelineView (main) ───────────────────────────────────────────────────────

export default function PipelineView() {
  const [pipelines, setPipelines] = useState<PipelineRun[]>([]);
  const [selected, setSelected] = useState<PipelineRun | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const wsRef = useRef<WebSocket | null>(null);

  async function refresh() {
    setLoading(true);
    try {
      const list = await pipelineApi.list();
      setPipelines(list);
      if (selected) {
        const updated = list.find((p) => p.id === selected.id);
        if (updated) setSelected(updated);
      }
    } catch {
      setError("Erro ao carregar pipelines.");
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
        const data = JSON.parse(event.data) as { type: string; run_id?: string };
        if (["pipeline_created", "pipeline_stage", "pipeline_completed", "pipeline_failed", "task_created"].includes(data.type)) {
          refresh();
        }
      } catch { /* ignore */ }
    };
    return () => ws.close();
  }, []);

  function handleRefresh(updated: PipelineRun) {
    setPipelines((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
    setSelected(updated);
  }

  const sorted = [...pipelines].sort(
    (a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
  );

  return (
    <div className="grid h-full grid-cols-[300px_1fr] gap-6 min-h-0">
      {/* Left — list */}
      <div className="flex flex-col gap-3 overflow-y-auto">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-700">Pipelines</h3>
          <button
            onClick={refresh}
            className="p-1 rounded hover:bg-slate-100 text-slate-500 transition"
            title="Atualizar"
          >
            <RefreshCw className={["h-4 w-4", loading ? "animate-spin" : ""].join(" ")} />
          </button>
        </div>

        {error && (
          <p className="text-xs text-red-600 rounded bg-red-50 px-3 py-2">{error}</p>
        )}

        {!loading && sorted.length === 0 && (
          <div className="rounded-lg border border-dashed border-slate-200 bg-white p-6 text-center">
            <GitMerge className="mx-auto h-8 w-8 text-slate-300 mb-2" />
            <p className="text-sm text-slate-400">Nenhum pipeline ainda.</p>
            <p className="text-xs text-slate-400 mt-1">
              Peça para a Platform AI iniciar um projeto.
            </p>
          </div>
        )}

        {sorted.map((run) => (
          <button
            key={run.id}
            onClick={() => setSelected(run)}
            className={[
              "w-full text-left rounded-lg border p-4 transition",
              selected?.id === run.id
                ? "border-blue-300 bg-blue-50 ring-1 ring-blue-200"
                : "border-line bg-white hover:border-slate-300",
            ].join(" ")}
          >
            <div className="flex items-start justify-between gap-2">
              <p className="font-medium text-sm leading-snug line-clamp-2 flex-1">{run.title}</p>
              <span
                className={[
                  "rounded-full px-2 py-0.5 text-xs font-medium shrink-0",
                  STATUS_BADGE[run.status] ?? "bg-slate-100 text-slate-600",
                ].join(" ")}
              >
                {STATUS_LABEL[run.status] ?? run.status}
              </span>
            </div>
            {run.current_stage && (
              <p className="mt-2 text-xs text-slate-500">
                Etapa: <span className="font-medium">{STAGE_LABELS[run.current_stage] ?? run.current_stage}</span>
              </p>
            )}
            <p className="mt-1 text-xs text-slate-400">{fmt(run.created_at)}</p>
          </button>
        ))}
      </div>

      {/* Right — detail */}
      <div className="overflow-y-auto">
        {selected ? (
          <PipelineDetail
            key={selected.id}
            run={selected}
            onRefresh={handleRefresh}
          />
        ) : (
          <div className="flex h-64 items-center justify-center rounded-lg border border-dashed border-slate-200 bg-white">
            <div className="text-center">
              <GitMerge className="mx-auto h-10 w-10 text-slate-200 mb-3" />
              <p className="text-sm text-slate-400">Selecione um pipeline para ver os detalhes.</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
