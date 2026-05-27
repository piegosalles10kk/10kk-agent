import React, { useState, useEffect } from 'react';
import { 
  FileCode, 
  Terminal, 
  Check, 
  X, 
  Eye, 
  History, 
  Shield, 
  Server,
  Code,
  FileDiff,
  Plus
} from 'lucide-react';
import { mcpApi, MCPServer, PatchRequest, FileOperationLog } from '../services/mcp';

const MCPView: React.FC = () => {
  const [servers, setServers] = useState<MCPServer[]>([]);
  const [patches, setPatches] = useState<PatchRequest[]>([]);
  const [logs, setLogs] = useState<FileOperationLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'patches' | 'servers' | 'logs'>('patches');

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      const [svs, pts, lgs] = await Promise.all([
        mcpApi.getServers(),
        mcpApi.getPatches(),
        mcpApi.getFileLogs()
      ]);
      setServers(svs);
      setPatches(pts);
      setLogs(lgs);
    } catch (error) {
      console.error('Error fetching MCP data:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleReview = async (id: string, decision: 'approved' | 'rejected') => {
    try {
      await mcpApi.reviewPatch(id, decision);
      fetchData();
    } catch (error) {
      console.error('Error reviewing patch:', error);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full text-slate-400">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-indigo-500"></div>
      </div>
    );
  }

  return (
    <div className="p-8 h-full overflow-y-auto bg-slate-50">
      <div className="max-w-6xl mx-auto">
        <header className="mb-10 flex justify-between items-start">
          <div>
            <div className="flex items-center gap-3 mb-2">
              <div className="p-2 bg-slate-900 rounded-lg text-white">
                <Shield size={24} />
              </div>
              <h1 className="text-3xl font-bold text-slate-900">MCP & Code Review</h1>
            </div>
            <p className="text-slate-500">Controle de acesso ao filesystem, servidores MCP e revisão de alterações propostas por agentes.</p>
          </div>
        </header>

        <div className="flex gap-4 mb-8 border-b border-slate-200">
          <button 
            onClick={() => setActiveTab('patches')}
            className={`px-6 py-3 font-bold transition-all border-b-2 ${
              activeTab === 'patches' ? 'border-indigo-600 text-indigo-600' : 'border-transparent text-slate-500 hover:text-slate-700'
            }`}
          >
            Pending Patches
          </button>
          <button 
            onClick={() => setActiveTab('servers')}
            className={`px-6 py-3 font-bold transition-all border-b-2 ${
              activeTab === 'servers' ? 'border-indigo-600 text-indigo-600' : 'border-transparent text-slate-500 hover:text-slate-700'
            }`}
          >
            MCP Servers
          </button>
          <button 
            onClick={() => setActiveTab('logs')}
            className={`px-6 py-3 font-bold transition-all border-b-2 ${
              activeTab === 'logs' ? 'border-indigo-600 text-indigo-600' : 'border-transparent text-slate-500 hover:text-slate-700'
            }`}
          >
            Audit Logs
          </button>
        </div>

        <div className="space-y-6">
          {activeTab === 'patches' && (
            patches.filter(p => p.status === 'pending').length === 0 ? (
              <EmptyState icon={FileCode} message="Nenhuma alteração pendente de revisão." />
            ) : (
              <div className="space-y-6">
                {patches.filter(p => p.status === 'pending').map(patch => (
                  <div key={patch.id} className="bg-white border border-slate-200 rounded-3xl overflow-hidden shadow-sm">
                    <div className="p-6 border-b border-slate-100 flex justify-between items-center bg-slate-50/50">
                      <div className="flex items-center gap-4">
                        <div className="p-3 bg-white border border-slate-200 rounded-2xl text-slate-600">
                          <FileDiff size={20} />
                        </div>
                        <div>
                          <h3 className="font-bold text-slate-900">{patch.file_path}</h3>
                          <p className="text-xs text-slate-500">AgentRun ID: {patch.agent_run_id}</p>
                        </div>
                      </div>
                      <div className="flex gap-3">
                        <button 
                          onClick={() => handleReview(patch.id, 'rejected')}
                          className="px-4 py-2 bg-white border border-slate-200 text-rose-600 rounded-xl font-bold flex items-center gap-2 hover:bg-rose-50 transition-all"
                        >
                          <X size={16} />
                          Rejeitar
                        </button>
                        <button 
                          onClick={() => handleReview(patch.id, 'approved')}
                          className="px-4 py-2 bg-indigo-600 text-white rounded-xl font-bold flex items-center gap-2 hover:bg-indigo-700 transition-all shadow-lg shadow-indigo-500/20"
                        >
                          <Check size={16} />
                          Aprovar Patch
                        </button>
                      </div>
                    </div>
                    <div className="p-6 bg-slate-950">
                      <pre className="text-[13px] font-mono text-slate-300 overflow-x-auto">
                        {patch.diff_content}
                      </pre>
                    </div>
                  </div>
                ))}
              </div>
            )
          )}

          {activeTab === 'servers' && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {servers.map(server => (
                <div key={server.id} className="bg-white border border-slate-200 rounded-3xl p-6 hover:shadow-xl transition-all group">
                  <div className="flex justify-between items-start mb-6">
                    <div className="p-4 bg-slate-100 rounded-2xl text-slate-600">
                      <Server size={24} />
                    </div>
                    <span className={`px-3 py-1 rounded-full text-[10px] font-bold uppercase ${
                      server.is_active ? 'bg-emerald-100 text-emerald-700' : 'bg-slate-100 text-slate-500'
                    }`}>
                      {server.is_active ? 'Online' : 'Offline'}
                    </span>
                  </div>
                  <h3 className="font-bold text-lg text-slate-900 mb-2">{server.name}</h3>
                  <div className="bg-slate-50 rounded-xl p-3 font-mono text-xs text-slate-600 mb-4 truncate">
                    {server.command} {server.args.join(' ')}
                  </div>
                  <div className="flex items-center gap-4 text-xs text-slate-500">
                    <span className="flex items-center gap-1"><History size={12} /> Created: {new Date(server.created_at).toLocaleDateString()}</span>
                  </div>
                </div>
              ))}
              <button className="border-2 border-dashed border-slate-300 rounded-3xl p-10 flex flex-col items-center justify-center gap-4 text-slate-400 hover:border-indigo-400 hover:text-indigo-500 transition-all group">
                <Plus size={32} className="group-hover:scale-110 transition-transform" />
                <span className="font-bold">Add MCP Server</span>
              </button>
            </div>
          )}

          {activeTab === 'logs' && (
            <div className="bg-white border border-slate-200 rounded-3xl overflow-hidden shadow-sm">
              <table className="w-full text-left">
                <thead className="bg-slate-50 text-slate-500 text-xs uppercase font-bold border-b border-slate-200">
                  <tr>
                    <th className="px-6 py-4">Operação</th>
                    <th className="px-6 py-4">Arquivo</th>
                    <th className="px-6 py-4">Timestamp</th>
                    <th className="px-6 py-4">Ação</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-sm">
                  {logs.map(log => (
                    <tr key={log.id} className="hover:bg-slate-50/50 transition-all">
                      <td className="px-6 py-4">
                        <span className={`px-2 py-1 rounded-md text-[10px] font-bold uppercase ${
                          log.op === 'write' ? 'bg-amber-100 text-amber-700' : 'bg-blue-100 text-blue-700'
                        }`}>
                          {log.op}
                        </span>
                      </td>
                      <td className="px-6 py-4 font-mono text-xs text-slate-600">{log.path}</td>
                      <td className="px-6 py-4 text-slate-500">{new Date(log.time).toLocaleString()}</td>
                      <td className="px-6 py-4">
                        <button className="text-indigo-600 hover:text-indigo-800 font-bold flex items-center gap-1">
                          <Eye size={14} /> Detail
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

const EmptyState = ({ icon: Icon, message }: any) => (
  <div className="text-center py-20 bg-white rounded-3xl border border-dashed border-slate-300">
    <Icon className="mx-auto text-slate-300 mb-4" size={48} />
    <p className="text-slate-500 text-lg">{message}</p>
  </div>
);

export default MCPView;
