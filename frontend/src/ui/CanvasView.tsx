import ReactFlow, { 
  Background, 
  Controls, 
  type Edge, 
  type Node, 
  applyNodeChanges, 
  applyEdgeChanges, 
  addEdge,
  Connection,
  OnNodesChange,
  OnEdgesChange,
  OnConnect
} from "reactflow";
import "reactflow/dist/style.css";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { Play, Save, Plus, Database, Bot, Terminal, CheckCircle, AlertTriangle } from "lucide-react";

import { workflowApi, type Graph, type GraphVersion, type WorkflowRunDetail, type GraphValidationResult } from "../services/workflows";
import type { Agent, Organization } from "../services/organization";

export function CanvasView() {
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [agents, setAgents] = useState<Agent[]>([]);
  const [graphs, setGraphs] = useState<Graph[]>([]);
  
  const [nodes, setNodes] = useState<Node[]>([]);
  const [edges, setEdges] = useState<Edge[]>([]);
  
  const [activeGraph, setActiveGraph] = useState<Graph | null>(null);
  const [activeVersion, setActiveVersion] = useState<GraphVersion | null>(null);
  const [runDetail, setRunDetail] = useState<WorkflowRunDetail | null>(null);
  const [validation, setValidation] = useState<GraphValidationResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const onNodesChange: OnNodesChange = useCallback(
    (changes) => setNodes((nds) => applyNodeChanges(changes, nds)),
    []
  );
  const onEdgesChange: OnEdgesChange = useCallback(
    (changes) => setEdges((eds) => applyEdgeChanges(changes, eds)),
    []
  );
  const onConnect: OnConnect = useCallback(
    (params: Connection) => setEdges((eds) => addEdge(params, eds)),
    []
  );

  async function refresh() {
    const [nextOrganizations, nextAgents, nextGraphs] = await Promise.all([
      workflowApi.organizations(), 
      workflowApi.agents(), 
      workflowApi.graphs()
    ]);
    setOrganizations(nextOrganizations);
    setAgents(nextAgents);
    setGraphs(nextGraphs);

    const graphToLoad =
      [...nextGraphs].reverse().find((graph) => graph.name.toLowerCase().includes("hierarquia")) ??
      nextGraphs[nextGraphs.length - 1];
    if (graphToLoad) {
      try {
        const version = await workflowApi.latestVersion(graphToLoad.id);
        setActiveGraph(graphToLoad);
        setActiveVersion(version);
        applySnapshot(version.snapshot);
        return;
      } catch {
        // Graphs can exist before their first version; fall back to the starter canvas.
      }
    }

    if (nextAgents.length > 0) {
      setNodes([
        { id: "input-1", type: "input", position: { x: 50, y: 150 }, data: { label: "Input" } },
        {
          id: `agent-${nextAgents[0].id}`,
          position: { x: 300, y: 150 },
          data: { label: `Agent: ${nextAgents[0].name}`, agent_id: nextAgents[0].id }
        },
        { id: "output-1", type: "output", position: { x: 550, y: 150 }, data: { label: "Output" } }
      ]);
      setEdges([
        { id: "e1-2", source: "input-1", target: `agent-${nextAgents[0].id}` },
        { id: "e2-3", source: `agent-${nextAgents[0].id}`, target: "output-1" }
      ]);
    }
  }

  useEffect(() => {
    refresh().catch(() => setError("Could not load canvas"));
  }, []);

  function applySnapshot(snapshot: GraphVersion["snapshot"]) {
    const snapshotNodes = Array.isArray(snapshot.nodes) ? snapshot.nodes : [];
    const snapshotEdges = Array.isArray(snapshot.edges) ? snapshot.edges : [];
    setNodes(
      snapshotNodes.map((item: any, index) => ({
        id: String(item.id ?? `node-${index}`),
        type: item.type ?? "default",
        position: item.position ?? { x: 80 + index * 220, y: 160 },
        data: item.data ?? { label: String(item.id ?? `Node ${index + 1}`) },
        style: nodeStyle(item.data?.kind, item.type)
      }))
    );
    setEdges(
      snapshotEdges.map((item: any, index) => ({
        id: String(item.id ?? `edge-${index}`),
        source: String(item.source),
        target: String(item.target),
        animated: item.animated ?? false
      }))
    );
  }

  const addAgentNode = (agent: Agent) => {
    const newNode: Node = {
      id: `agent-${agent.id}-${Date.now()}`,
      position: { x: 100, y: 100 },
      data: { label: `Agent: ${agent.name}`, agent_id: agent.id },
      style: { background: '#1e293b', color: '#fff', border: '1px solid #334155', borderRadius: '12px', padding: '10px' }
    };
    setNodes((nds) => [...nds, newNode]);
  };

  async function saveGraph(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const organizationId = String(data.get("organization_id"));
    try {
      const graph = await workflowApi.createGraph({ name: String(data.get("name")), organization_id: organizationId });
      const version = await workflowApi.createVersion(graph.id, {
        nodes: nodes.map((node) => ({
          id: node.id,
          type: node.id.includes("agent") ? "agent" : node.type || "default",
          position: node.position,
          data: node.data
        })),
        edges: edges.map((edge) => ({ id: edge.id, source: edge.source, target: edge.target }))
      });
      setActiveGraph(graph);
      setActiveVersion(version);
      await refresh();
      alert("Graph saved successfully!");
    } catch (e) {
      setError("Failed to save graph");
    }
  }

  async function runWorkflow() {
    if (!activeVersion) return;
    const run = await workflowApi.runWorkflow(activeVersion.id);
    setRunDetail(await workflowApi.runDetail(run.id));
  }

  async function validateGraph() {
    if (!activeGraph) return;
    try {
      const result = await workflowApi.validateGraph(activeGraph.id);
      setValidation(result);
    } catch {
      setError("Validation failed");
    }
  }

  return (
    <div className="flex flex-col h-full gap-6">
      <div className="flex justify-between items-end">
        <div>
          <h3 className="text-2xl font-bold">Workflow Designer</h3>
          <p className="text-sm text-slate-500">Desenhe workflows visuais encadeando agentes e ferramentas.</p>
        </div>
        <div className="flex gap-2">
          {activeGraph && <span className="bg-emerald-500/10 text-emerald-500 px-3 py-1 rounded-full text-xs font-bold border border-emerald-500/20">Ativo: {activeGraph.name} v{activeVersion?.version}</span>}
        </div>
      </div>

      <div className="grid grid-cols-[1fr_300px] gap-6 flex-1 min-h-[600px]">
        <div aria-label="Workflow canvas" className="relative rounded-3xl border border-slate-200 bg-white overflow-hidden shadow-sm">
          <ReactFlow 
            nodes={nodes} 
            edges={edges} 
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            onConnect={onConnect}
            fitView
          >
            <Background color="#cbd5e1" gap={20} />
            <Controls />
          </ReactFlow>
          
          <div className="absolute top-4 left-4 flex gap-2">
            <form onSubmit={saveGraph} className="flex gap-2 bg-white/80 backdrop-blur-md p-2 rounded-2xl border border-slate-200 shadow-xl">
              <select name="organization_id" className="text-xs border-none bg-transparent focus:ring-0">
                {organizations.map(org => <option key={org.id} value={org.id}>{org.name}</option>)}
              </select>
              <select
                aria-label="Graph"
                className="text-xs border-none bg-transparent focus:ring-0 max-w-56"
                value={activeGraph?.id ?? ""}
                onChange={async (event) => {
                  const graph = graphs.find((item) => item.id === event.target.value) ?? null;
                  setActiveGraph(graph);
                  if (!graph) return;
                  const version = await workflowApi.latestVersion(graph.id);
                  setActiveVersion(version);
                  applySnapshot(version.snapshot);
                }}
              >
                <option value="" disabled>Selecione um canvas</option>
                {graphs.map(graph => <option key={graph.id} value={graph.id}>{graph.name}</option>)}
              </select>
              <input name="name" className="text-xs border-none bg-transparent focus:ring-0 w-32" placeholder="Nome do Workflow" defaultValue="Main Workflow" />
              <button type="submit" aria-label="Save Graph" className="bg-slate-900 text-white p-2 rounded-xl hover:bg-slate-800 transition-all">
                <Save size={16} />
              </button>
            </form>
            <button 
              onClick={runWorkflow} 
              disabled={!activeVersion} 
              aria-label="Executar Workflow"
              className="bg-emerald-500 text-slate-950 p-2 px-4 rounded-2xl font-bold flex items-center gap-2 hover:bg-emerald-400 disabled:opacity-30 transition-all shadow-lg shadow-emerald-500/20"
            >
              <Play size={16} fill="currentColor" />
              Executar
            </button>
            <button
              onClick={validateGraph}
              disabled={!activeGraph}
              className="bg-amber-500 text-slate-950 p-2 px-4 rounded-2xl font-bold flex items-center gap-2 hover:bg-amber-400 disabled:opacity-30 transition-all shadow-lg shadow-amber-500/20"
            >
              <AlertTriangle size={16} />
              Validate
            </button>
          </div>
        </div>

        <aside className="space-y-6">
          {validation && (
            <div className={`rounded-3xl border p-6 shadow-sm ${validation.valid ? 'bg-emerald-50 border-emerald-200' : 'bg-rose-50 border-rose-200'}`}>
              <h4 className="font-bold mb-3 flex items-center gap-2">
                {validation.valid ? <CheckCircle size={18} className="text-emerald-500" /> : <AlertTriangle size={18} className="text-rose-500" />}
                {validation.valid ? 'Graph Valid' : 'Graph Issues'}
              </h4>
              {validation.errors.length > 0 && (
                <div className="mb-2">
                  <div className="text-xs font-bold text-rose-600 mb-1">Errors:</div>
                  {validation.errors.map((e, i) => <div key={i} className="text-xs text-rose-600 ml-2">• {e}</div>)}
                </div>
              )}
              {validation.warnings.length > 0 && (
                <div>
                  <div className="text-xs font-bold text-amber-600 mb-1">Warnings:</div>
                  {validation.warnings.map((w, i) => <div key={i} className="text-xs text-amber-600 ml-2">• {w}</div>)}
                </div>
              )}
              <button onClick={() => setValidation(null)} className="text-xs text-slate-400 mt-2 hover:underline">Dismiss</button>
            </div>
          )}
          <div className="bg-white rounded-3xl border border-slate-200 p-6 shadow-sm">
            <h4 className="font-bold mb-4 flex items-center gap-2">
              <Bot size={18} className="text-blue-500" />
              Agentes Disponíveis
            </h4>
            <div className="space-y-2 max-h-[300px] overflow-y-auto pr-2">
              {agents.map(agent => (
                <button 
                  key={agent.id}
                  onClick={() => addAgentNode(agent)}
                  className="w-full flex items-center justify-between p-3 rounded-2xl border border-slate-100 hover:border-blue-500/30 hover:bg-blue-50/50 transition-all text-left group"
                >
                  <span className="text-sm font-medium text-slate-700">{agent.name}</span>
                  <Plus size={14} className="text-slate-400 group-hover:text-blue-500" />
                </button>
              ))}
            </div>
          </div>

          <div className="bg-slate-900 rounded-3xl p-6 text-white shadow-xl">
            <h4 className="font-bold mb-4 flex items-center gap-2 text-emerald-400">
              <Terminal size={18} />
              Execution Logs
            </h4>
            <div className="space-y-3 text-[10px] font-mono max-h-[250px] overflow-y-auto pr-2 scrollbar-hide">
              {!runDetail && <p className="text-slate-500 italic">Aguardando execução...</p>}
              {runDetail?.execution_events.map((event) => (
                <div key={event.id} className="border-l-2 border-emerald-500/30 pl-3 py-1">
                  <span className="text-emerald-400">[{event.event_type}]</span> {event.message}
                </div>
              ))}
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}

function nodeStyle(kind?: string, type?: string) {
  if (type === "input" || type === "output") return undefined;
  if (kind === "organization") {
    return { background: "#0f172a", color: "#fff", border: "1px solid #0f172a", borderRadius: "8px", padding: "12px", minWidth: 220 };
  }
  if (kind === "department") {
    return { background: "#ecfeff", color: "#164e63", border: "1px solid #67e8f9", borderRadius: "8px", padding: "10px", minWidth: 220 };
  }
  if (kind === "team") {
    return { background: "#f0fdf4", color: "#166534", border: "1px solid #86efac", borderRadius: "8px", padding: "10px", minWidth: 220 };
  }
  if (kind === "agent" || type === "agent") {
    return { background: "#ffffff", color: "#0f172a", border: "1px solid #cbd5e1", borderRadius: "8px", padding: "10px", minWidth: 220, whiteSpace: "pre-line" };
  }
  return { borderRadius: "8px", minWidth: 180 };
}
