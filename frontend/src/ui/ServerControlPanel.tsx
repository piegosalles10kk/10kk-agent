import { useEffect, useState } from "react";
import { Activity, ArrowLeft, Cpu, FileText, FolderOpen, HardDrive, Play, RefreshCw, Server, Terminal, Trash2 } from "lucide-react";

const BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

interface AgentNode {
  id: string;
  name: string;
  os: string;
  arch: string;
  status: string;
  version: string;
  ipAddress: string | null;
  lastPing: string | null;
  createdAt: string;
}

interface FileEntry {
  name: string;
  path: string;
  isDir: boolean;
  size: number;
}

interface Metrics {
  cpuPercent: number;
  memPercent: number;
  memUsed: number;
  memTotal: number;
  diskPercent: number;
  diskUsed: number;
  diskTotal: number;
}

export function ServerControlPanel({ node, onBack, onDelete, deleting }: { node: AgentNode; onBack: () => void; onDelete: () => void; deleting?: boolean }) {
  const [tab, setTab] = useState<"console" | "files" | "metrics" | "scripts">("console");
  const [command, setCommand] = useState("");
  const [output, setOutput] = useState<string[]>([]);
  const [files, setFiles] = useState<FileEntry[]>([]);
  const [filePath, setFilePath] = useState("");
  const [pathInput, setPathInput] = useState("");
  const [fileContent, setFileContent] = useState("");
  const [statusLine, setStatusLine] = useState("");
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [scripts, setScripts] = useState<Array<{ title: string; command: string }>>([]);
  const [newScript, setNewScript] = useState({ title: "", command: "" });

  useEffect(() => {
    if (tab === "metrics") refreshMetrics();
    if (tab === "files") listFiles("");
  }, [tab, node.id]);

  async function sendCmd(action: string, extra: Record<string, any> = {}) {
    try {
      const response = await fetch(`${BASE}/api/v1/agent/nodes/${node.id}/command`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action, ...extra })
      });
      const body = await response.json().catch(() => ({}));
      if (!response.ok) return { error: body.detail ?? `HTTP ${response.status}` };
      return body;
    } catch {
      return { error: "Falha ao contactar backend." };
    }
  }

  async function runShell() {
    if (!command.trim()) return;
    const nextCommand = command.trim();
    setOutput((current) => [...current, `$ ${nextCommand}`, "executando..."]);
    setCommand("");
    setBusyAction("console");
    const result = await sendCmd("shell", { command: nextCommand, projectId: "host" });
    setOutput((current) => {
      const withoutPending = current[current.length - 1] === "executando..." ? current.slice(0, -1) : current;
      return [...withoutPending, result.stdout || result.stderr || result.message || result.error || "(sem saida)"];
    });
    setBusyAction(null);
  }

  async function listFiles(path: string) {
    setFilePath(path);
    setPathInput(path);
    setFileContent("");
    setStatusLine("Carregando arquivos...");
    setBusyAction("files");
    const result = await sendCmd("list_files", { path, projectId: "host" });
    const nextFiles = result?.files ?? result?.entries;
    if (nextFiles) {
      setFiles(nextFiles);
      setStatusLine(`${nextFiles.length} item(ns) em ${path || "."}`);
    } else {
      setFiles([]);
      setStatusLine(result?.message || result?.error || "Nao foi possivel listar este caminho.");
    }
    setBusyAction(null);
  }

  async function readFile(path: string) {
    setStatusLine("Lendo arquivo...");
    setBusyAction("files");
    const result = await sendCmd("read_file", { path, projectId: "host" });
    if (result?.content) setFileContent(result.content);
    setStatusLine(result?.error || result?.message || path);
    setBusyAction(null);
  }

  async function refreshMetrics() {
    setStatusLine("Atualizando metricas...");
    setBusyAction("metrics");
    const result = await sendCmd("metrics");
    if (!result?.error) {
      const source = result.data ?? result;
      setMetrics({
        cpuPercent: Number(source.cpuPercent ?? source.cpu_percent ?? 0),
        memPercent: Number(source.memPercent ?? source.mem_percent ?? 0),
        memUsed: Number(source.memUsed ?? source.mem_used ?? 0),
        memTotal: Number(source.memTotal ?? source.mem_total ?? 0),
        diskPercent: Number(source.diskPercent ?? source.disk_percent ?? 0),
        diskUsed: Number(source.diskUsed ?? source.disk_used ?? 0),
        diskTotal: Number(source.diskTotal ?? source.disk_total ?? 0)
      });
      setStatusLine("Metricas atualizadas.");
    } else {
      setStatusLine(result.error || result.message || "Nao foi possivel carregar metricas.");
    }
    setBusyAction(null);
  }

  function addScript() {
    if (!newScript.title || !newScript.command) return;
    setScripts((current) => [...current, { ...newScript }]);
    setNewScript({ title: "", command: "" });
  }

  return (
    <div className="flex h-full flex-col bg-slate-900 text-slate-300">
      <div className="flex items-center justify-between gap-4 border-b border-slate-700 bg-slate-800 px-4 py-3">
        <div className="flex min-w-0 items-center gap-3">
          <button onClick={onBack} className="rounded-md p-1.5 text-slate-400 hover:bg-slate-700 hover:text-white" title="Voltar para lista">
            <ArrowLeft size={16} />
          </button>
          <Server size={18} className="shrink-0 text-emerald-400" />
          <div className="min-w-0">
            <p className="truncate text-sm font-bold text-white">{node.name}</p>
            <p className="truncate text-[10px] text-slate-400">{node.os} / {node.status} / /servers/{node.id}</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <div className="flex gap-1 rounded-lg bg-slate-700 p-0.5">
            {(["console", "files", "metrics", "scripts"] as const).map((item) => (
              <button
                key={item}
                onClick={() => setTab(item)}
                className={`rounded-md px-3 py-1.5 text-[10px] font-bold uppercase tracking-wider transition ${tab === item ? "bg-slate-900 text-white" : "text-slate-400 hover:text-white"}`}
              >
                {item === "console" && <Terminal size={12} className="mr-1 inline" />}
                {item === "files" && <FolderOpen size={12} className="mr-1 inline" />}
                {item === "metrics" && <Activity size={12} className="mr-1 inline" />}
                {item === "scripts" && <FileText size={12} className="mr-1 inline" />}
                {item}
              </button>
            ))}
          </div>
          <button onClick={onDelete} className="rounded-md p-2 text-slate-400 hover:bg-red-500/10 hover:text-red-300" title="Excluir servidor">
            {deleting ? <RefreshCw size={15} className="animate-spin" /> : <Trash2 size={15} />}
          </button>
        </div>
      </div>

      <div className="min-h-0 flex-1 overflow-hidden">
        {tab === "console" ? (
          <div className="flex h-full flex-col">
            <div className="min-h-0 flex-1 space-y-1 overflow-y-auto p-4 font-mono text-xs">
              {output.length === 0 ? <p className="text-slate-600 italic">Console pronto. Digite um comando abaixo.</p> : null}
              {output.map((line, index) => (
                <div key={`${line}-${index}`} className={line.startsWith("$") ? "text-emerald-400" : "whitespace-pre-wrap text-slate-400"}>
                  {line}
                </div>
              ))}
            </div>
            <div className="flex gap-2 border-t border-slate-700 bg-slate-800 p-3">
              <span className="pt-2 font-mono text-xs text-emerald-400">$</span>
              <input
                value={command}
                onChange={(event) => setCommand(event.target.value)}
                onKeyDown={(event) => event.key === "Enter" && runShell()}
                placeholder="docker ps, dir, Get-Process..."
                className="flex-1 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 font-mono text-xs text-white outline-none focus:border-emerald-500"
              />
              <button onClick={runShell} className="rounded-lg bg-emerald-600 px-4 py-2 text-xs font-bold text-white hover:bg-emerald-500">
                <Play size={14} />
              </button>
            </div>
          </div>
        ) : null}

        {tab === "files" ? (
          <div className="flex h-full flex-col">
            <div className="flex items-center gap-2 border-b border-slate-700 px-4 py-2 text-[10px]">
              <button onClick={() => listFiles("")} className="rounded bg-slate-800 px-2 py-1 text-emerald-400 hover:bg-slate-700">.</button>
              <button onClick={() => listFiles("C:\\")} className="rounded bg-slate-800 px-2 py-1 text-slate-300 hover:bg-slate-700">C:\</button>
              <button onClick={() => listFiles("/")} className="rounded bg-slate-800 px-2 py-1 text-slate-300 hover:bg-slate-700">/</button>
              <input
                value={pathInput}
                onChange={(event) => setPathInput(event.target.value)}
                onKeyDown={(event) => event.key === "Enter" && listFiles(pathInput)}
                placeholder="C:\\, C:\\Users, /var/www, /home..."
                className="min-w-0 flex-1 rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[10px] text-white outline-none focus:border-emerald-500"
              />
              <button onClick={() => listFiles(pathInput)} className="rounded bg-emerald-600 px-3 py-1 font-bold text-white hover:bg-emerald-500">
                {busyAction === "files" ? "..." : "Abrir"}
              </button>
            </div>
            <div className="flex min-h-0 flex-1">
              <div className="w-72 overflow-y-auto border-r border-slate-700">
                {files.length === 0 ? <p className="p-3 text-[10px] text-slate-500">{statusLine || "Informe um caminho para listar."}</p> : null}
                {files.map((file) => (
                  <button key={file.path} onClick={() => file.isDir ? listFiles(file.path) : readFile(file.path)} className="flex w-full items-center gap-2 px-3 py-2 text-left text-[10px] hover:bg-slate-800">
                    {file.isDir ? <FolderOpen size={12} className="text-amber-400" /> : <FileText size={12} className="text-slate-500" />}
                    <span className="truncate">{file.name}</span>
                    {!file.isDir ? <span className="ml-auto shrink-0 text-slate-600">{fmtBytes(file.size)}</span> : null}
                  </button>
                ))}
              </div>
              <div className="min-w-0 flex-1 overflow-auto p-4">
                <p className="mb-3 truncate text-[10px] text-slate-500">{statusLine || filePath}</p>
                {fileContent ? <pre className="whitespace-pre-wrap font-mono text-[10px] text-slate-400">{fileContent.slice(0, 10000)}</pre> : <p className="text-xs text-slate-600">Selecione um arquivo.</p>}
              </div>
            </div>
          </div>
        ) : null}

        {tab === "metrics" ? (
          <div className="space-y-6 p-6">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-white">Metricas</h3>
              <button onClick={refreshMetrics} className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-700">
                <RefreshCw size={14} className={busyAction === "metrics" ? "animate-spin" : ""} />
              </button>
            </div>
            {metrics ? (
              <div className="space-y-4">
                <MetricBar icon={Cpu} label="CPU" value={metrics.cpuPercent} />
                <MetricBar icon={HardDrive} label="RAM" value={metrics.memPercent} detail={`${fmtBytes(metrics.memUsed)} / ${fmtBytes(metrics.memTotal)}`} />
                <MetricBar icon={FolderOpen} label="Disco" value={metrics.diskPercent} detail={`${fmtBytes(metrics.diskUsed)} / ${fmtBytes(metrics.diskTotal)}`} />
              </div>
            ) : <p className="text-xs text-slate-600">{statusLine || "Clique em atualizar para carregar metricas."}</p>}
          </div>
        ) : null}

        {tab === "scripts" ? (
          <div className="space-y-4 p-4">
            <div className="rounded-xl border border-slate-700 bg-slate-800 p-4">
              <p className="mb-3 text-[10px] font-bold uppercase text-slate-400">Novo script local</p>
              <input placeholder="Titulo" value={newScript.title} onChange={(event) => setNewScript({ ...newScript, title: event.target.value })} className="mb-2 w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-white" />
              <textarea placeholder="Comando" value={newScript.command} onChange={(event) => setNewScript({ ...newScript, command: event.target.value })} className="mb-2 h-20 w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 font-mono text-xs text-white" />
              <button onClick={addScript} className="w-full rounded-lg bg-emerald-600 py-2 text-xs font-bold text-white">Adicionar</button>
            </div>
            {scripts.map((script, index) => (
              <div key={`${script.title}-${index}`} className="flex items-center justify-between rounded-xl border border-slate-700 bg-slate-800 p-4">
                <div className="min-w-0">
                  <p className="text-xs font-bold text-white">{script.title}</p>
                  <p className="mt-1 truncate font-mono text-[10px] text-slate-400">{script.command}</p>
                </div>
                <button onClick={() => { setCommand(script.command); setTab("console"); }} className="rounded-lg bg-slate-700 p-2 text-white hover:bg-slate-600">
                  <Play size={12} />
                </button>
              </div>
            ))}
          </div>
        ) : null}
      </div>
    </div>
  );
}

function MetricBar({ icon: Icon, label, value, detail }: { icon: typeof Cpu; label: string; value: number; detail?: string }) {
  return (
    <div>
      <div className="mb-1.5 flex justify-between text-[10px]">
        <span className="flex items-center gap-1.5 text-slate-400"><Icon size={12} /> {label}</span>
        <span className="text-slate-300">{value.toFixed(1)}%</span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-slate-700">
        <div className={`h-full rounded-full ${value > 80 ? "bg-red-500" : value > 60 ? "bg-amber-500" : "bg-emerald-500"}`} style={{ width: `${Math.min(value, 100)}%` }} />
      </div>
      {detail ? <p className="mt-0.5 text-[9px] text-slate-500">{detail}</p> : null}
    </div>
  );
}

function fmtBytes(bytes: number) {
  if (bytes > 1e9) return `${(bytes / 1e9).toFixed(1)} GB`;
  if (bytes > 1e6) return `${(bytes / 1e6).toFixed(1)} MB`;
  if (bytes > 1e3) return `${(bytes / 1e3).toFixed(1)} KB`;
  return `${bytes} B`;
}
