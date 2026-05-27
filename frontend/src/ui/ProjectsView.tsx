import {
  BookOpen,
  ChevronDown,
  ChevronRight,
  File,
  Folder,
  FolderOpen,
  Play,
  Plus,
  RefreshCw,
  Search,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { useState, useEffect } from "react";
import { MarkdownView } from "./MarkdownRenderer";

const BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

// ── types ─────────────────────────────────────────────────────────────────────

interface Project {
  id: string;
  name: string;
  description: string | null;
  local_path: string | null;
  organization_id: string | null;
  created_at: string;
}

interface FileNode {
  name: string;
  path: string;
  type: "file" | "dir";
  size?: number;
  children?: FileNode[];
}

// ── api ───────────────────────────────────────────────────────────────────────

const api = {
  list: async (): Promise<Project[]> => {
    const r = await fetch(`${BASE}/api/projects`);
    if (!r.ok) throw new Error("Erro ao listar projetos");
    return r.json();
  },
  create: async (data: { name: string; description: string; local_path: string }): Promise<Project> => {
    const r = await fetch(`${BASE}/api/projects`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    if (!r.ok) throw new Error(await r.text());
    return r.json();
  },
  remove: async (id: string) => {
    const r = await fetch(`${BASE}/api/projects/${id}`, { method: "DELETE" });
    if (!r.ok) throw new Error(await r.text());
  },
  files: async (id: string): Promise<FileNode[]> => {
    const r = await fetch(`${BASE}/api/projects/${id}/files`);
    if (!r.ok) throw new Error(await r.text());
    return r.json();
  },
  ingest: async (id: string): Promise<{ documents: number; chunks: number; index_id: string }> => {
    const r = await fetch(`${BASE}/api/projects/${id}/ingest`, { method: "POST" });
    if (!r.ok) throw new Error(await r.text());
    return r.json();
  },
  query: async (id: string, query: string, topK = 5): Promise<{ text: string; score: number; source: string }[]> => {
    const r = await fetch(`${BASE}/api/projects/${id}/kb/query`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query, top_k: topK, score_threshold: 0.0 }),
    });
    if (!r.ok) throw new Error(await r.text());
    return r.json();
  },
  autodoc: async (id: string): Promise<{ content: string; preview: string; indexed: number }> => {
    const r = await fetch(`${BASE}/api/projects/${id}/kb/autodoc`, { method: "POST" });
    if (!r.ok) throw new Error(await r.text());
    return r.json();
  },
};

// ── AutodocModal ───────────────────────────────────────────────────────────────

function AutodocModal({ projectName, content, onClose }: { projectName: string; content: string; onClose: () => void }) {
  useEffect(() => {
    function onKey(e: KeyboardEvent) { if (e.key === "Escape") onClose(); }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/50 backdrop-blur-sm p-4 overflow-y-auto">
      <div className="mt-8 mb-8 w-full max-w-3xl rounded-2xl border border-line bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-line px-6 py-4 sticky top-0 bg-white rounded-t-2xl z-10">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-purple-500" />
            <h2 className="font-semibold text-slate-800">Documentação — {projectName}</h2>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 transition"
          >
            <X className="h-5 w-5" />
          </button>
        </div>
        <div className="px-8 py-6">
          <MarkdownView content={content} />
        </div>
      </div>
    </div>
  );
}

// ── FileTree ──────────────────────────────────────────────────────────────────

function FileTreeNode({ node, depth = 0 }: { node: FileNode; depth?: number }) {
  const [open, setOpen] = useState(depth < 1);
  const isDir = node.type === "dir";

  return (
    <div>
      <button
        onClick={() => isDir && setOpen((v) => !v)}
        className={[
          "flex w-full items-center gap-1.5 rounded px-2 py-0.5 text-xs text-left transition hover:bg-slate-100",
          isDir ? "cursor-pointer font-medium text-slate-700" : "cursor-default text-slate-500",
        ].join(" ")}
        style={{ paddingLeft: `${8 + depth * 16}px` }}
      >
        {isDir ? (
          open ? (
            <><ChevronDown className="h-3 w-3 shrink-0 text-slate-400" /><FolderOpen className="h-3.5 w-3.5 shrink-0 text-amber-400" /></>
          ) : (
            <><ChevronRight className="h-3 w-3 shrink-0 text-slate-400" /><Folder className="h-3.5 w-3.5 shrink-0 text-amber-400" /></>
          )
        ) : (
          <><span className="w-3" /><File className="h-3.5 w-3.5 shrink-0 text-slate-300" /></>
        )}
        <span className="truncate">{node.name}</span>
        {!isDir && node.size !== undefined && (
          <span className="ml-auto text-slate-300">{node.size < 1024 ? `${node.size}B` : `${(node.size / 1024).toFixed(1)}KB`}</span>
        )}
      </button>
      {isDir && open && node.children && (
        <div>
          {node.children.map((child) => (
            <FileTreeNode key={child.path} node={child} depth={depth + 1} />
          ))}
        </div>
      )}
    </div>
  );
}

// ── AddProjectModal ────────────────────────────────────────────────────────────

function AddProjectModal({ onSave, onClose }: { onSave: (p: Project) => void; onClose: () => void }) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [localPath, setLocalPath] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit() {
    if (!name.trim()) { setError("Nome obrigatório"); return; }
    setSaving(true);
    setError(null);
    try {
      const p = await api.create({ name: name.trim(), description: description.trim(), local_path: localPath.trim() });
      onSave(p);
    } catch (e) {
      setError(String(e));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
      <div className="w-[480px] rounded-xl border border-line bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-line px-5 py-4">
          <h3 className="font-semibold">Novo Projeto</h3>
          <button onClick={onClose} className="rounded p-1 hover:bg-slate-100 text-slate-400"><X className="h-4 w-4" /></button>
        </div>
        <div className="flex flex-col gap-4 p-5">
          {error && <p className="text-xs text-red-600 rounded bg-red-50 px-3 py-2">{error}</p>}
          <label className="flex flex-col gap-1.5 text-xs font-medium text-slate-600">
            Nome *
            <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Meu Projeto" className="rounded border border-line px-3 py-2 text-sm focus:outline-none focus:ring-1 focus:ring-blue-300" />
          </label>
          <label className="flex flex-col gap-1.5 text-xs font-medium text-slate-600">
            Descrição
            <textarea value={description} onChange={(e) => setDescription(e.target.value)} rows={2} placeholder="Descrição do projeto..." className="rounded border border-line px-3 py-2 text-sm resize-none focus:outline-none focus:ring-1 focus:ring-blue-300" />
          </label>
          <label className="flex flex-col gap-1.5 text-xs font-medium text-slate-600">
            Pasta local (caminho completo)
            <input value={localPath} onChange={(e) => setLocalPath(e.target.value)} placeholder="/host/users/dev/Desktop/DEV/meu-projeto" className="rounded border border-line px-3 py-2 text-sm font-mono focus:outline-none focus:ring-1 focus:ring-blue-300" />
            <span className="text-xs text-slate-400 font-normal">
              Use o caminho do container. Seu Desktop está em <code className="bg-slate-100 px-1 rounded">/host/users/dev/Desktop/</code>
            </span>
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <button onClick={onClose} className="rounded px-4 py-2 text-sm text-slate-600 hover:bg-slate-100">Cancelar</button>
            <button onClick={handleSubmit} disabled={saving} className="rounded bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50">
              {saving ? "Salvando..." : "Criar"}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

// ── ProjectDetail ─────────────────────────────────────────────────────────────

function ProjectDetail({ project, onDelete }: { project: Project; onDelete: () => void }) {
  const [tab, setTab] = useState<"files" | "kb">("files");
  const [files, setFiles] = useState<FileNode[]>([]);
  const [filesLoading, setFilesLoading] = useState(false);
  const [filesError, setFilesError] = useState<string | null>(null);

  const [query, setQuery] = useState("");
  const [results, setResults] = useState<{ text: string; score: number; source: string }[]>([]);
  const [queryLoading, setQueryLoading] = useState(false);

  const [ingestLoading, setIngestLoading] = useState(false);
  const [ingestResult, setIngestResult] = useState<string | null>(null);
  const [autodocLoading, setAutodocLoading] = useState(false);
  const [autodocContent, setAutodocContent] = useState<string | null>(null);
  const [showAutodocModal, setShowAutodocModal] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  useEffect(() => {
    if (tab === "files" && project.local_path) loadFiles();
  }, [project.id, tab]);

  async function loadFiles() {
    setFilesLoading(true);
    setFilesError(null);
    try {
      setFiles(await api.files(project.id));
    } catch (e) {
      setFilesError(String(e));
    } finally {
      setFilesLoading(false);
    }
  }

  async function handleIngest() {
    setIngestLoading(true);
    setActionError(null);
    setIngestResult(null);
    try {
      const r = await api.ingest(project.id);
      setIngestResult(`${r.documents ?? "?"} documentos indexados (${r.chunks ?? 0} chunks) na KB.`);
    } catch (e) {
      setActionError(String(e));
    } finally {
      setIngestLoading(false);
    }
  }

  async function handleAutodoc() {
    setAutodocLoading(true);
    setActionError(null);
    setAutodocContent(null);
    try {
      const r = await api.autodoc(project.id);
      setAutodocContent(r.content ?? r.preview ?? "Documentação gerada e indexada.");
      setShowAutodocModal(true);
    } catch (e) {
      setActionError(String(e));
    } finally {
      setAutodocLoading(false);
    }
  }

  async function handleQuery() {
    if (!query.trim()) return;
    setQueryLoading(true);
    try {
      setResults(await api.query(project.id, query));
    } catch (e) {
      setActionError(String(e));
    } finally {
      setQueryLoading(false);
    }
  }

  return (
    <div className="flex flex-col gap-4 min-w-0">
      {/* Header */}
      <div className="rounded-lg border border-line bg-white p-5">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h3 className="text-lg font-semibold">{project.name}</h3>
            {project.description && <p className="mt-0.5 text-sm text-slate-500">{project.description}</p>}
            {project.local_path && (
              <p className="mt-1 font-mono text-xs text-slate-400">{project.local_path}</p>
            )}
          </div>
          <button onClick={onDelete} className="flex items-center gap-1 rounded px-2 py-1.5 text-xs font-medium text-red-600 hover:bg-red-50 transition">
            <Trash2 className="h-3.5 w-3.5" /> Excluir
          </button>
        </div>

        {/* Actions */}
        <div className="mt-4 flex gap-2 flex-wrap">
          {project.local_path && (
            <button onClick={handleIngest} disabled={ingestLoading} className="flex items-center gap-1.5 rounded bg-slate-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50 transition">
              <Play className={["h-3.5 w-3.5", ingestLoading ? "animate-pulse" : ""].join(" ")} />
              {ingestLoading ? "Indexando..." : "Indexar pasta na KB"}
            </button>
          )}
          <button onClick={handleAutodoc} disabled={autodocLoading} className="flex items-center gap-1.5 rounded bg-purple-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-purple-700 disabled:opacity-50 transition">
            <Sparkles className={["h-3.5 w-3.5", autodocLoading ? "animate-spin" : ""].join(" ")} />
            {autodocLoading ? "Gerando..." : "Autodoc (IA)"}
          </button>
        </div>

        {actionError && <p className="mt-2 text-xs text-red-600 rounded bg-red-50 px-3 py-2">{actionError}</p>}
        {ingestResult && <p className="mt-2 text-xs text-green-700 rounded bg-green-50 px-3 py-2">{ingestResult}</p>}
        {autodocContent && (
          <button
            onClick={() => setShowAutodocModal(true)}
            className="mt-3 flex w-full items-center justify-center gap-1.5 rounded border border-purple-200 bg-purple-50 px-3 py-2 text-xs font-medium text-purple-700 hover:bg-purple-100 transition"
          >
            <Sparkles className="h-3.5 w-3.5" />
            Documentação gerada — clique para visualizar
          </button>
        )}
      </div>

      {/* Tabs */}
      <div className="flex gap-1">
        {(["files", "kb"] as const).map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={[
              "rounded-md px-3 py-1.5 text-xs font-medium transition",
              tab === t ? "bg-slate-800 text-white" : "bg-white border border-line text-slate-600 hover:bg-slate-50",
            ].join(" ")}
          >
            {t === "files" ? "Arquivos" : "Knowledge Base"}
          </button>
        ))}
      </div>

      {/* Files tab */}
      {tab === "files" && (
        <div className="rounded-lg border border-line bg-white p-4">
          <div className="flex items-center justify-between mb-3">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Árvore de arquivos</p>
            <button onClick={loadFiles} className="p-1 rounded hover:bg-slate-100 text-slate-400">
              <RefreshCw className={["h-3.5 w-3.5", filesLoading ? "animate-spin" : ""].join(" ")} />
            </button>
          </div>
          {!project.local_path ? (
            <p className="text-sm text-slate-400 italic">Nenhuma pasta local configurada.</p>
          ) : filesError ? (
            <p className="text-xs text-red-600">{filesError}</p>
          ) : filesLoading ? (
            <p className="text-xs text-slate-400">Carregando...</p>
          ) : files.length === 0 ? (
            <p className="text-xs text-slate-400">Pasta vazia ou inacessível.</p>
          ) : (
            <div className="overflow-y-auto max-h-80">
              {files.map((node) => <FileTreeNode key={node.path} node={node} />)}
            </div>
          )}
        </div>
      )}

      {/* KB tab */}
      {tab === "kb" && (
        <div className="rounded-lg border border-line bg-white p-4 flex flex-col gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-400 mb-2">Consultar Knowledge Base</p>
            <div className="flex gap-2">
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && handleQuery()}
                placeholder="Pesquisar na KB deste projeto..."
                className="flex-1 rounded border border-line px-3 py-2 text-sm focus:outline-none focus:ring-1 focus:ring-blue-300"
              />
              <button
                onClick={handleQuery}
                disabled={queryLoading || !query.trim()}
                className="flex items-center gap-1.5 rounded bg-blue-600 px-3 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50 transition"
              >
                <Search className="h-4 w-4" />
                {queryLoading ? "..." : "Buscar"}
              </button>
            </div>
          </div>

          {results.length > 0 && (
            <div className="flex flex-col gap-2">
              {results.map((r, i) => (
                <div key={i} className="rounded border border-line bg-slate-50 p-3">
                  <div className="flex items-center justify-between mb-1">
                    <span className="text-xs font-medium text-slate-500">{r.source || "kb"}</span>
                    <span className="text-xs text-slate-400">score: {r.score.toFixed(3)}</span>
                  </div>
                  <p className="text-xs text-slate-700 whitespace-pre-wrap font-mono">{r.text}</p>
                </div>
              ))}
            </div>
          )}

          {results.length === 0 && query && !queryLoading && (
            <p className="text-sm text-slate-400 italic">Nenhum resultado. Tente indexar a pasta primeiro.</p>
          )}
        </div>
      )}

      {showAutodocModal && autodocContent && (
        <AutodocModal
          projectName={project.name}
          content={autodocContent}
          onClose={() => setShowAutodocModal(false)}
        />
      )}
    </div>
  );
}

// ── ProjectsView ──────────────────────────────────────────────────────────────

export default function ProjectsView() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selected, setSelected] = useState<Project | null>(null);
  const [loading, setLoading] = useState(true);
  const [showAdd, setShowAdd] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      setProjects(await api.list());
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { load(); }, []);

  async function handleDelete() {
    if (!selected) return;
    if (!confirm(`Excluir projeto "${selected.name}"?`)) return;
    try {
      await api.remove(selected.id);
      setSelected(null);
      await load();
    } catch (e) {
      setError(String(e));
    }
  }

  function handleSave(p: Project) {
    setProjects((prev) => [p, ...prev]);
    setSelected(p);
    setShowAdd(false);
  }

  return (
    <div className="grid h-full grid-cols-[280px_1fr] gap-6 min-h-0">
      {/* Left */}
      <div className="flex flex-col gap-3 overflow-y-auto">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-700">Projetos</h3>
          <div className="flex gap-1">
            <button onClick={load} className="p-1.5 rounded hover:bg-slate-100 text-slate-500"><RefreshCw className={["h-3.5 w-3.5", loading ? "animate-spin" : ""].join(" ")} /></button>
            <button onClick={() => setShowAdd(true)} className="flex items-center gap-1 rounded bg-blue-600 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-blue-700 transition">
              <Plus className="h-3.5 w-3.5" /> Novo
            </button>
          </div>
        </div>

        {error && <p className="text-xs text-red-600 rounded bg-red-50 px-3 py-2">{error}</p>}

        {!loading && projects.length === 0 && (
          <div className="rounded-lg border border-dashed border-slate-200 bg-white p-6 text-center">
            <BookOpen className="mx-auto h-8 w-8 text-slate-300 mb-2" />
            <p className="text-sm text-slate-400">Nenhum projeto ainda.</p>
            <p className="text-xs text-slate-400 mt-1">Adicione uma pasta local para começar.</p>
          </div>
        )}

        {projects.map((p) => (
          <button
            key={p.id}
            onClick={() => setSelected(p)}
            className={[
              "w-full text-left rounded-lg border p-3 transition",
              selected?.id === p.id
                ? "border-blue-300 bg-blue-50 ring-1 ring-blue-200"
                : "border-line bg-white hover:border-slate-300",
            ].join(" ")}
          >
            <p className="font-medium text-sm">{p.name}</p>
            {p.local_path && <p className="mt-0.5 text-xs font-mono text-slate-400 truncate">{p.local_path}</p>}
            {p.description && <p className="mt-0.5 text-xs text-slate-500 truncate">{p.description}</p>}
          </button>
        ))}
      </div>

      {/* Right */}
      <div className="overflow-y-auto">
        {selected ? (
          <ProjectDetail
            key={selected.id}
            project={selected}
            onDelete={handleDelete}
          />
        ) : (
          <div className="flex h-64 items-center justify-center rounded-lg border border-dashed border-slate-200 bg-white">
            <div className="text-center">
              <BookOpen className="mx-auto h-10 w-10 text-slate-200 mb-3" />
              <p className="text-sm text-slate-400">Selecione um projeto para explorar.</p>
            </div>
          </div>
        )}
      </div>

      {showAdd && <AddProjectModal onSave={handleSave} onClose={() => setShowAdd(false)} />}
    </div>
  );
}
