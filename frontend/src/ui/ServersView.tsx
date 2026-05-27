import { useEffect, useMemo, useState } from "react";
import {
  Check,
  Copy,
  Monitor,
  Plus,
  RefreshCw,
  Search,
  Server,
  Terminal,
  Trash2,
  Wifi,
  WifiOff
} from "lucide-react";

import { ServerControlPanel } from "./ServerControlPanel";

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

export function ServersView() {
  const [nodes, setNodes] = useState<AgentNode[]>([]);
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [serverName, setServerName] = useState("");
  const [step, setStep] = useState<"name" | "command">("name");
  const [enrollData, setEnrollData] = useState<{ enrollToken: string; nodeId: string; nodeName: string } | null>(null);
  const [osTab, setOsTab] = useState<"linux" | "windows">("windows");
  const [copied, setCopied] = useState(false);
  const [deleting, setDeleting] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<"all" | "online" | "offline">("all");
  const [selectedId, setSelectedId] = useState(() => selectedIdFromPath());

  const selectedNode = nodes.find((node) => node.id === selectedId) ?? null;
  const filteredNodes = useMemo(() => {
    const normalized = query.trim().toLowerCase();
    return nodes.filter((node) => {
      const matchesQuery = !normalized || [node.name, node.os, node.version, node.ipAddress ?? ""].some((value) => value.toLowerCase().includes(normalized));
      const matchesStatus =
        statusFilter === "all" ||
        (statusFilter === "online" && node.status === "ONLINE") ||
        (statusFilter === "offline" && node.status !== "ONLINE");
      return matchesQuery && matchesStatus;
    });
  }, [nodes, query, statusFilter]);

  const onlineCount = nodes.filter((node) => node.status === "ONLINE").length;
  const offlineCount = nodes.length - onlineCount;
  const osCount = new Set(nodes.map((node) => node.os || "unknown")).size;

  async function fetchNodes() {
    try {
      const response = await fetch(`${BASE}/api/v1/agent/nodes`);
      setNodes(await response.json());
    } catch {
      // Keep the last known list visible.
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    fetchNodes();
    const interval = window.setInterval(fetchNodes, 5000);
    const onPopState = () => setSelectedId(selectedIdFromPath());
    window.addEventListener("popstate", onPopState);
    if (!window.location.pathname.startsWith("/servers")) {
      window.history.replaceState({}, "", "/servers");
    }
    return () => {
      window.clearInterval(interval);
      window.removeEventListener("popstate", onPopState);
    };
  }, []);

  function openNode(nodeId: string) {
    window.history.pushState({}, "", `/servers/${nodeId}`);
    setSelectedId(nodeId);
  }

  function openList() {
    window.history.pushState({}, "", "/servers");
    setSelectedId("");
  }

  async function generateInstall() {
    if (!serverName.trim()) return;
    const response = await fetch(`${BASE}/api/v1/agent/nodes`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: serverName.trim() })
    });
    const data = await response.json();
    setEnrollData({
      enrollToken: data.data.enrollToken,
      nodeId: data.data.node.id,
      nodeName: data.data.node.name
    });
    setStep("command");
    await fetchNodes();
  }

  function getDomain() {
    if (window.location.hostname === "localhost") return "localhost:8000";
    return window.location.host;
  }

  function getInstallCommand(os: "linux" | "windows") {
    if (!enrollData) return "";
    const domain = getDomain();
    const wsUrl = `ws://${domain}/ws/agent`;
    const token = enrollData.enrollToken;
    if (os === "linux") {
      return `curl -sSL http://${domain}/downloads/install.sh | sudo bash -s -- --token "${token}" --master "${wsUrl}"`;
    }
    return `Remove-Item -Path "C:\\install.ps1" -ErrorAction SilentlyContinue; Invoke-WebRequest -UseBasicParsing -Uri "http://${domain}/downloads/install.ps1" -OutFile "C:\\install.ps1"; powershell.exe -ExecutionPolicy Bypass -Command "& 'C:\\install.ps1' -token '${token}' -master '${wsUrl}'"`;
  }

  function copyCommand(os: "linux" | "windows") {
    navigator.clipboard.writeText(getInstallCommand(os));
    setCopied(true);
    window.setTimeout(() => setCopied(false), 2000);
  }

  async function deleteNode(id: string) {
    setDeleting(id);
    try {
      await fetch(`${BASE}/api/v1/agent/nodes/${id}`, { method: "DELETE" });
      if (selectedId === id) openList();
      await fetchNodes();
    } finally {
      setDeleting(null);
    }
  }

  function closeModal() {
    setShowCreate(false);
    setServerName("");
    setStep("name");
    setEnrollData(null);
    setCopied(false);
  }

  return (
    <div className="flex h-[calc(100vh-150px)] min-h-0 flex-col overflow-hidden">
      <div className="mb-4 flex items-start justify-between gap-4">
        <div>
          <h3 className="text-lg font-semibold">Servidores</h3>
          <p className="mt-1 text-sm text-slate-600">Agentes instalados, status de conexao e operacao remota.</p>
        </div>
        <div className="flex gap-2">
          <button type="button" onClick={fetchNodes} className="flex h-10 items-center gap-2 rounded-md border border-line bg-white px-3 text-sm font-semibold text-slate-600">
            <RefreshCw className="h-4 w-4" />
            Atualizar
          </button>
          <button type="button" onClick={() => setShowCreate(true)} className="flex h-10 items-center gap-2 rounded-md bg-ink px-3 text-sm font-semibold text-white">
            <Plus className="h-4 w-4" />
            Vincular servidor
          </button>
        </div>
      </div>

      <div className="mb-4 grid grid-cols-4 gap-3">
        <StatCard label="Total" value={nodes.length} icon={Server} />
        <StatCard label="Online" value={onlineCount} icon={Wifi} tone="green" />
        <StatCard label="Offline" value={offlineCount} icon={WifiOff} tone="slate" />
        <StatCard label="Sistemas" value={osCount} icon={Monitor} tone="blue" />
      </div>

      <div className="grid min-h-0 flex-1 grid-cols-[360px_minmax(0,1fr)] gap-4 overflow-hidden">
        <aside className="flex min-h-0 flex-col rounded-md border border-line bg-white">
          <div className="border-b border-line p-4">
            <label className="flex h-10 items-center gap-2 rounded-md border border-line px-3 text-sm">
              <Search className="h-4 w-4 text-slate-400" />
              <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Buscar servidor" className="min-w-0 flex-1 outline-none" />
            </label>
            <div className="mt-3 grid grid-cols-3 gap-1 rounded-md bg-panel p-1">
              {(["all", "online", "offline"] as const).map((item) => (
                <button
                  key={item}
                  type="button"
                  onClick={() => setStatusFilter(item)}
                  className={["h-8 rounded text-xs font-semibold", statusFilter === item ? "bg-white text-ink shadow-sm" : "text-slate-500"].join(" ")}
                >
                  {item === "all" ? "Todos" : item === "online" ? "Online" : "Offline"}
                </button>
              ))}
            </div>
          </div>

          <div className="min-h-0 flex-1 overflow-y-auto p-2">
            {loading ? <p className="p-4 text-sm text-slate-500">Carregando servidores...</p> : null}
            {!loading && filteredNodes.length === 0 ? (
              <div className="p-8 text-center text-sm text-slate-500">
                <Server className="mx-auto mb-3 h-8 w-8 text-slate-300" />
                Nenhum servidor encontrado.
              </div>
            ) : null}
            {filteredNodes.map((node) => (
              <a
                key={node.id}
                href={`/servers/${node.id}`}
                onClick={(event) => {
                  event.preventDefault();
                  openNode(node.id);
                }}
                className={[
                  "mb-2 block rounded-md border p-3 transition",
                  selectedId === node.id ? "border-ink bg-slate-50" : "border-line hover:bg-panel"
                ].join(" ")}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-ink">{node.name}</p>
                    <p className="mt-1 truncate text-xs text-slate-500">{serverEndpoint(node.id)}</p>
                  </div>
                  <StatusBadge status={node.status} />
                </div>
                <div className="mt-3 grid grid-cols-2 gap-2 text-xs text-slate-500">
                  <span className="truncate">{node.os || "unknown"}</span>
                  <span className="truncate text-right">{node.version || "sem versao"}</span>
                  <span className="truncate font-mono">{node.ipAddress || "-"}</span>
                  <span className="truncate text-right">{formatPing(node.lastPing)}</span>
                </div>
              </a>
            ))}
          </div>
        </aside>

        <section className="min-h-0 overflow-hidden rounded-md border border-line bg-white">
          {selectedNode ? (
            <ServerControlPanel node={selectedNode} onBack={openList} onDelete={() => deleteNode(selectedNode.id)} deleting={deleting === selectedNode.id} />
          ) : (
            <div className="flex h-full flex-col items-center justify-center p-10 text-center">
              <Server className="mb-4 h-10 w-10 text-slate-300" />
              <h4 className="text-base font-semibold">Selecione um servidor</h4>
              <p className="mt-2 max-w-md text-sm leading-6 text-slate-500">
                Cada item da lista abre em seu proprio link, como <span className="font-mono text-slate-700">/servers/item</span>, para voce poder compartilhar ou voltar direto ao servidor.
              </p>
            </div>
          )}
        </section>
      </div>

      {showCreate ? (
        <InstallModal
          step={step}
          serverName={serverName}
          setServerName={setServerName}
          generateInstall={generateInstall}
          closeModal={closeModal}
          enrollData={enrollData}
          osTab={osTab}
          setOsTab={setOsTab}
          copied={copied}
          copyCommand={copyCommand}
          getInstallCommand={getInstallCommand}
        />
      ) : null}
    </div>
  );
}

function StatCard({ label, value, icon: Icon, tone = "slate" }: { label: string; value: number; icon: typeof Server; tone?: "slate" | "green" | "blue" }) {
  const color = tone === "green" ? "text-emerald-600" : tone === "blue" ? "text-blue-600" : "text-slate-700";
  return (
    <article className="rounded-md border border-line bg-white p-4">
      <div className="flex items-center gap-2 text-xs font-semibold uppercase text-slate-500">
        <Icon className="h-4 w-4" />
        {label}
      </div>
      <p className={`mt-3 text-2xl font-semibold ${color}`}>{value}</p>
    </article>
  );
}

function StatusBadge({ status }: { status: string }) {
  const online = status === "ONLINE";
  return (
    <span className={["inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[10px] font-bold", online ? "bg-emerald-50 text-emerald-700" : "bg-slate-100 text-slate-500"].join(" ")}>
      <span className={["h-1.5 w-1.5 rounded-full", online ? "animate-pulse bg-emerald-500" : "bg-slate-400"].join(" ")} />
      {status}
    </span>
  );
}

function InstallModal(props: {
  step: "name" | "command";
  serverName: string;
  setServerName: (value: string) => void;
  generateInstall: () => void;
  closeModal: () => void;
  enrollData: { enrollToken: string; nodeId: string; nodeName: string } | null;
  osTab: "linux" | "windows";
  setOsTab: (value: "linux" | "windows") => void;
  copied: boolean;
  copyCommand: (os: "linux" | "windows") => void;
  getInstallCommand: (os: "linux" | "windows") => string;
}) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" onClick={(event) => event.target === event.currentTarget && props.closeModal()}>
      {props.step === "name" ? (
        <div className="w-full max-w-md rounded-md border border-line bg-white p-5 shadow-xl">
          <h3 className="text-lg font-semibold">Vincular servidor</h3>
          <p className="mt-1 text-sm text-slate-500">Crie um node e gere o comando de instalacao.</p>
          <input
            value={props.serverName}
            onChange={(event) => props.setServerName(event.target.value)}
            onKeyDown={(event) => event.key === "Enter" && props.generateInstall()}
            className="mt-4 h-11 w-full rounded-md border border-line px-3 text-sm outline-none focus:border-slate-400"
            placeholder="Ex: VPS-Producao"
            autoFocus
          />
          <div className="mt-4 flex gap-2">
            <button onClick={props.generateInstall} disabled={!props.serverName.trim()} className="h-10 flex-1 rounded-md bg-ink px-3 text-sm font-semibold text-white disabled:opacity-40">
              Gerar comando
            </button>
            <button onClick={props.closeModal} className="h-10 flex-1 rounded-md border border-line px-3 text-sm font-semibold">
              Cancelar
            </button>
          </div>
        </div>
      ) : (
        <div className="w-full max-w-3xl rounded-md border border-line bg-white p-5 shadow-xl">
          <div className="flex items-start justify-between gap-4">
            <div>
              <h3 className="text-lg font-semibold">Instalar agente</h3>
              <p className="mt-1 text-sm text-slate-500">Execute no servidor {props.enrollData?.nodeName}.</p>
            </div>
            <span className="rounded bg-amber-50 px-2 py-1 text-xs font-semibold text-amber-700">Token valido por 1 hora</span>
          </div>
          <div className="mt-4 grid grid-cols-2 gap-1 rounded-md bg-panel p-1">
            <button onClick={() => props.setOsTab("windows")} className={["h-9 rounded text-sm font-semibold", props.osTab === "windows" ? "bg-white shadow-sm" : "text-slate-500"].join(" ")}>
              Windows
            </button>
            <button onClick={() => props.setOsTab("linux")} className={["h-9 rounded text-sm font-semibold", props.osTab === "linux" ? "bg-white shadow-sm" : "text-slate-500"].join(" ")}>
              Linux / macOS
            </button>
          </div>
          <div className="relative mt-4">
            <pre className="max-h-64 overflow-auto rounded-md bg-slate-950 p-4 pr-24 text-xs leading-6 text-emerald-300">{props.getInstallCommand(props.osTab)}</pre>
            <button onClick={() => props.copyCommand(props.osTab)} className="absolute right-3 top-3 flex h-8 items-center gap-1.5 rounded-md bg-slate-800 px-3 text-xs font-semibold text-slate-200">
              {props.copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
              {props.copied ? "Copiado" : "Copiar"}
            </button>
          </div>
          <div className="mt-4 rounded-md bg-slate-50 p-3 text-xs leading-5 text-slate-600">
            Logs no Windows: <span className="font-mono">C:\ProgramData\10KK-Agent\install.log</span> e <span className="font-mono">C:\ProgramData\10KK-Agent\agent.log</span>.
          </div>
          <button onClick={props.closeModal} className="mt-4 h-10 w-full rounded-md border border-line px-3 text-sm font-semibold">
            Fechar
          </button>
        </div>
      )}
    </div>
  );
}

function selectedIdFromPath() {
  const match = window.location.pathname.match(/^\/servers\/([^/]+)$/);
  return match?.[1] ?? "";
}

function serverEndpoint(id: string) {
  return `/servers/${id}`;
}

function formatPing(value: string | null) {
  if (!value) return "sem ping";
  return new Date(value).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
}
