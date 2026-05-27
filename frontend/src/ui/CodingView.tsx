import React, { useState, useEffect } from 'react';
import { 
  Code2, 
  Terminal, 
  Cpu, 
  Layers, 
  GitBranch, 
  CheckCircle2, 
  XCircle, 
  Play, 
  Settings, 
  Shield, 
  History, 
  MoreVertical,
  ChevronRight,
  ExternalLink,
  GitPullRequest,
  Box,
  Command,
  FileCode
} from 'lucide-react';
import { codingApi as defaultApi, CodingProvider, CodingRun } from '../services/coding';

interface CodingViewProps {
  api?: typeof defaultApi;
}

const CodingView: React.FC<CodingViewProps> = ({ api = defaultApi }) => {
  const [providers, setProviders] = useState<CodingProvider[]>([]);
  const [runs, setRuns] = useState<CodingRun[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'agents' | 'runs' | 'diffs'>('agents');

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      const [ps, rs] = await Promise.all([
        api.getProviders(),
        api.getRuns()
      ]);
      setProviders(ps);
      setRuns(rs);
    } catch (error) {
      console.error('Error fetching coding data:', error);
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full text-slate-400 bg-slate-950">
        <div data-testid="loading-spinner" className="animate-spin rounded-full h-8 w-8 border-b-2 border-indigo-500"></div>
      </div>
    );
  }

  return (
    <div className="p-8 h-full overflow-y-auto bg-slate-950 text-slate-300 font-mono selection:bg-indigo-500/30">
      <div className="max-w-[1600px] mx-auto">
        {/* Top Navigation */}
        <header className="mb-10 flex flex-col md:flex-row justify-between items-start md:items-end gap-6 border-b border-slate-800 pb-8">
          <div>
            <div className="flex items-center gap-3 mb-2">
              <div className="p-2 bg-indigo-500/10 rounded-lg text-indigo-400 border border-indigo-500/20">
                <Code2 size={24} />
              </div>
              <h1 className="text-3xl font-black text-white tracking-tighter uppercase italic">Developer Operations</h1>
            </div>
            <p className="text-slate-500 text-xs uppercase tracking-[0.2em]">Autonomous Coding Agents & MCP Integration</p>
          </div>
          
          <nav className="flex gap-1 bg-slate-900/50 p-1 rounded-xl border border-slate-800">
            {['agents', 'runs', 'diffs'].map((tab) => (
              <button 
                key={tab}
                onClick={() => setActiveTab(tab as any)}
                className={`px-6 py-2 rounded-lg text-xs font-black uppercase transition-all ${
                  activeTab === tab 
                  ? 'bg-indigo-600 text-white shadow-lg shadow-indigo-500/20' 
                  : 'text-slate-500 hover:text-slate-300'
                }`}
              >
                {tab}
              </button>
            ))}
          </nav>
        </header>

        {activeTab === 'agents' && (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            {providers.length === 0 ? (
              <div className="col-span-full py-20 bg-slate-900 border border-slate-800 rounded-[2rem] text-center">
                <Terminal size={48} className="mx-auto mb-4 text-slate-800" />
                <p className="text-slate-500 font-bold text-sm mb-2">No Coding Providers Configured</p>
                <p className="text-slate-600 text-xs">Register a provider (Claude Code, Codex, Ollama) via Settings → Coding Agents to get started.</p>
              </div>
            ) : (
              providers.map(p => (
                <ProviderCard key={p.id} name={p.name} type={p.provider_type} status={p.status} seniority="Mixed" mode={p.execution_mode} />
              ))
            )}
          </div>
        )}

        {activeTab === 'runs' && (
          <div className="space-y-4">
             <div className="bg-slate-900 border border-slate-800 rounded-2xl overflow-hidden">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-950 text-slate-500 uppercase font-black tracking-widest border-b border-slate-800">
                    <tr>
                      <th className="px-6 py-4">Run ID</th>
                      <th className="px-6 py-4">Agent</th>
                      <th className="px-6 py-4">Task</th>
                      <th className="px-6 py-4">Status</th>
                      <th className="px-6 py-4 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800">
                    {runs.length === 0 ? (
                       <tr><td colSpan={5} className="px-6 py-12 text-center text-slate-600 text-xs">No coding runs yet. Trigger a coding task to see execution history here.</td></tr>
                    ) : (
                      runs.map(r => (
                        <RunRow key={r.id} id={r.id.slice(0,8)} agent={r.agent_id} task={r.task_prompt} status={r.status} />
                      ))
                    )}
                  </tbody>
                </table>
             </div>
          </div>
        )}

        {activeTab === 'diffs' && (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
            <div className="lg:col-span-1 space-y-4">
              <h3 className="text-xs font-black text-slate-500 uppercase tracking-widest mb-4">Pending Reviews</h3>
              <DiffListItem file="backend/app/main.py" author="Claude Code" lines="+12 -2" time="2m ago" active />
              <DiffListItem file="frontend/src/ui/App.tsx" author="Codex CLI" lines="+45 -10" time="15m ago" />
              <DiffListItem file="backend/app/auth.py" author="Lead Developer" lines="+5 -0" time="1h ago" />
            </div>
            <div className="lg:col-span-2 bg-slate-900 border border-slate-800 rounded-3xl p-8 relative">
               <div className="flex justify-between items-center mb-6">
                 <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-xl bg-slate-950 border border-slate-800 flex items-center justify-center text-indigo-400">
                      <FileCode size={20} />
                    </div>
                    <div>
                      <div className="text-sm font-bold text-white">backend/app/main.py</div>
                      <div className="text-[10px] text-slate-500">Proposed by Claude Code v1</div>
                    </div>
                 </div>
                 <div className="flex gap-2">
                   <button className="px-4 py-2 bg-rose-500/10 text-rose-500 rounded-xl text-[10px] font-black uppercase border border-rose-500/20 hover:bg-rose-500/20">Reject</button>
                   <button className="px-4 py-2 bg-emerald-500 text-white rounded-xl text-[10px] font-black uppercase shadow-lg shadow-emerald-500/20">Apply Patch</button>
                 </div>
               </div>
               
               <div className="bg-slate-950 rounded-2xl p-6 font-mono text-[11px] leading-relaxed border border-slate-800 overflow-x-auto">
                 <pre className="text-slate-400">
                   {`--- a/backend/app/main.py
+++ b/backend/app/main.py
@@ -12,6 +12,12 @@
-from app.database import Base
+from app.database import Base, engine
 
+@app.on_event("startup")
+def startup_db():
+    Base.metadata.create_all(bind=engine)
+
 @app.get("/")
 def read_root():`}
                 </pre>
               </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

const ProviderCard = ({ name, type, status, seniority, mode }: any) => (
  <div className="bg-slate-900 border border-slate-800 p-6 rounded-3xl hover:border-indigo-500/50 transition-all group relative overflow-hidden">
    <div className="absolute top-0 right-0 p-4 opacity-5 group-hover:opacity-10 transition-opacity">
      <Box size={80} />
    </div>
    <div className="flex justify-between items-start mb-6">
      <div className="p-3 bg-slate-950 rounded-2xl border border-slate-800 group-hover:border-indigo-500/30 transition-colors">
        <Terminal size={20} className="text-indigo-400" />
      </div>
      <div className={`px-2 py-0.5 rounded text-[8px] font-black uppercase tracking-widest ${
        status === 'active' ? 'bg-emerald-500/10 text-emerald-500' : 'bg-rose-500/10 text-rose-500'
      }`}>
        {status}
      </div>
    </div>
    <h3 className="text-sm font-black text-white mb-1 group-hover:text-indigo-400 transition-colors">{name}</h3>
    <div className="text-[10px] text-slate-500 font-mono mb-4 uppercase tracking-tighter">{type}</div>
    
    <div className="grid grid-cols-2 gap-4 pt-4 border-t border-slate-800/50">
       <div>
         <div className="text-[8px] text-slate-600 font-black uppercase mb-1">Execution</div>
         <div className="text-[10px] text-slate-400 font-bold">{mode}</div>
       </div>
       <div>
         <div className="text-[8px] text-slate-600 font-black uppercase mb-1">Seniority</div>
         <div className="text-[10px] text-slate-400 font-bold">{seniority}</div>
       </div>
    </div>
  </div>
);

const RunRow = ({ id, agent, task, status }: any) => (
  <tr className="hover:bg-slate-900/50 transition-colors group">
    <td className="px-6 py-4 font-mono text-indigo-400">#{id}</td>
    <td className="px-6 py-4">
      <div className="flex items-center gap-2">
        <div className="w-6 h-6 rounded-lg bg-slate-950 border border-slate-800 flex items-center justify-center text-slate-500">
          <Command size={12} />
        </div>
        <span className="font-bold text-white text-[11px]">{agent}</span>
      </div>
    </td>
    <td className="px-6 py-4 text-slate-400 truncate max-w-[200px]">{task}</td>
    <td className="px-6 py-4">
      <div className={`px-3 py-1 rounded-full text-[9px] font-black uppercase w-fit tracking-widest ${
        status === 'ready_for_review' ? 'bg-amber-500/10 text-amber-500 border border-amber-500/20' : 
        status === 'running' ? 'bg-blue-500/10 text-blue-500 border border-blue-500/20 animate-pulse' :
        'bg-slate-800 text-slate-400'
      }`}>
        {status.replace(/_/g, ' ')}
      </div>
    </td>
    <td className="px-6 py-4 text-right">
       <button className="p-2 text-slate-500 hover:text-white transition-colors">
         <ChevronRight size={16} />
       </button>
    </td>
  </tr>
);

const DiffListItem = ({ file, author, lines, time, active }: any) => (
  <div className={`p-4 rounded-2xl border transition-all cursor-pointer group ${
    active ? 'bg-indigo-600 border-indigo-500 shadow-xl shadow-indigo-500/20' : 'bg-slate-900 border-slate-800 hover:border-slate-700'
  }`}>
    <div className="flex justify-between items-start mb-2">
      <div className={`text-[11px] font-bold ${active ? 'text-white' : 'text-slate-300'}`}>{file}</div>
      <div className={`text-[9px] font-mono ${active ? 'text-indigo-200' : 'text-emerald-400'}`}>{lines}</div>
    </div>
    <div className="flex justify-between items-center text-[9px] font-black uppercase tracking-widest">
      <span className={active ? 'text-indigo-100' : 'text-slate-500'}>{author}</span>
      <span className={active ? 'text-indigo-200' : 'text-slate-600'}>{time}</span>
    </div>
  </div>
);

export default CodingView;
