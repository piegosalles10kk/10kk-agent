import React, { useState, useEffect, useRef } from 'react';
import {
  Server,
  Activity,
  Terminal as TerminalIcon,
  ShieldAlert,
  Plus,
  Cpu,
  Database,
  HardDrive,
  RefreshCw,
  Search,
  CheckCircle,
  XCircle,
  Clock,
  Key,
  FileText,
  Trash2
} from 'lucide-react';
import { remoteOpsApi as defaultApi, RemoteHost, CommandRun, SSHCredential, SessionRecord, SSHHostSummary, createTerminalWebSocket } from '../services/remoteOps';

interface RemoteOpsViewProps {
  api?: typeof defaultApi;
}

const RemoteOpsView: React.FC<RemoteOpsViewProps> = ({ api = defaultApi }) => {
  const [hosts, setHosts] = useState<RemoteHost[]>([]);
  const [activeHostId, setActiveHostId] = useState<string | null>(null);
  const [runs, setRuns] = useState<CommandRun[]>([]);
  const [credentials, setCredentials] = useState<SSHCredential[]>([]);
  const [auditRecords, setAuditRecords] = useState<SessionRecord[]>([]);
  const [hostStatus, setHostStatus] = useState<SSHHostSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'overview' | 'terminal' | 'audit' | 'credentials'>('overview');
  const [command, setCommand] = useState('');
  const [showNewHost, setShowNewHost] = useState(false);
  const [showNewCred, setShowNewCred] = useState(false);
  const [terminalOutput, setTerminalOutput] = useState<string[]>([]);
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => { fetchData(); }, []);

  const fetchData = async () => {
    try {
      const [hs, creds] = await Promise.all([api.getHosts(), api.getCredentials()]);
      setHosts(hs);
      setCredentials(creds);
      if (hs.length > 0 && !activeHostId) setActiveHostId(hs[0].id);
    } catch (error) {
      console.error('Error fetching data:', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (activeHostId) {
      fetchRuns(activeHostId);
      fetchAudit(activeHostId);
      fetchHostStatus(activeHostId);
    }
  }, [activeHostId]);

  useEffect(() => {
    return () => {
      if (wsRef.current) wsRef.current.close();
    };
  }, []);

  const fetchRuns = async (hostId: string) => {
    try { setRuns(await api.getRuns(hostId)); } catch {}
  };

  const fetchAudit = async (hostId: string) => {
    try { setAuditRecords(await api.getAudit(hostId)); } catch {}
  };

  const fetchHostStatus = async (hostId: string) => {
    try { setHostStatus(await api.getHostStatus(hostId)); } catch {}
  };

  const handleRunCommand = async () => {
    if (!command.trim() || !activeHostId) return;
    try {
      await api.runCommand(activeHostId, command);
      setCommand('');
      fetchRuns(activeHostId);
      fetchAudit(activeHostId);
    } catch {}
  };

  const handleConnectTerminal = () => {
    if (!activeHostId) return;
    if (wsRef.current) wsRef.current.close();
    setTerminalOutput([]);
    const ws = createTerminalWebSocket(activeHostId);
    wsRef.current = ws;
    ws.onmessage = (event) => {
      setTerminalOutput(prev => [...prev, typeof event.data === 'string' ? event.data : '[binary data]']);
    };
    ws.onclose = () => { setTerminalOutput(prev => [...prev, '\n--- Terminal disconnected ---']); };
  };

  const handleDisconnectTerminal = () => {
    if (wsRef.current) { wsRef.current.close(); wsRef.current = null; }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full text-slate-400">
        <div data-testid="loading-spinner" className="animate-spin rounded-full h-8 w-8 border-b-2 border-slate-900"></div>
      </div>
    );
  }

  const activeHost = hosts.find(h => h.id === activeHostId);

  return (
    <div className="p-8 h-full overflow-y-auto bg-slate-900 text-slate-300">
      <div className="max-w-6xl mx-auto">
        <header className="mb-10 flex justify-between items-start">
          <div>
            <div className="flex items-center gap-3 mb-2">
              <div className="p-2 bg-slate-800 rounded-lg text-emerald-400">
                <Server size={24} />
              </div>
              <h1 className="text-3xl font-bold text-white">RemoteOps Console</h1>
            </div>
            <p className="text-slate-500">Gestao de infraestrutura, SSH e monitoramento de ativos remotos.</p>
          </div>
          <div className="flex gap-3">
            <button onClick={() => setShowNewCred(true)} className="bg-slate-800 text-slate-300 px-5 py-3 rounded-2xl font-bold flex items-center gap-2 hover:bg-slate-700 transition-all border border-slate-700">
              <Key size={18} />
              Add Credential
            </button>
            <button onClick={() => setShowNewHost(true)} className="bg-emerald-600 text-white px-6 py-3 rounded-2xl font-bold flex items-center gap-2 hover:bg-emerald-500 transition-all shadow-lg shadow-emerald-900/20">
              <Plus size={20} />
              Connect New Host
            </button>
          </div>
        </header>

        <div className="grid grid-cols-1 lg:grid-cols-[280px_1fr] gap-8">
          <aside className="space-y-4">
            <div className="relative mb-6">
              <Search className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-500" size={16} />
              <input
                type="text"
                placeholder="Search hosts..."
                className="w-full bg-slate-800 border border-slate-700 rounded-xl py-3 pl-12 pr-4 text-sm focus:border-emerald-500 outline-none transition-all"
              />
            </div>
            {hosts.map(host => (
              <button
                key={host.id}
                onClick={() => setActiveHostId(host.id)}
                className={`w-full text-left p-4 rounded-2xl transition-all border ${
                  activeHostId === host.id
                    ? 'bg-slate-800 border-emerald-500/50 text-white shadow-lg'
                    : 'bg-slate-800/40 border-slate-700 text-slate-400 hover:border-slate-600'
                }`}
              >
                <div className="flex items-center justify-between mb-2">
                  <div className="flex items-center gap-2">
                    <div className={`w-2 h-2 rounded-full ${host.is_active ? 'bg-emerald-500 animate-pulse' : 'bg-slate-600'}`}></div>
                    <span className="font-bold text-sm truncate">{host.name}</span>
                  </div>
                  <span className="text-[10px] opacity-50 font-mono">{host.port}</span>
                </div>
                <div className="text-[10px] opacity-50 font-mono truncate">{host.host}</div>
              </button>
            ))}

            {showNewHost && (
              <NewHostForm
                credentials={credentials}
                onSubmit={async (data) => {
                  try {
                    await api.createHost(data as any);
                    setShowNewHost(false);
                    fetchData();
                  } catch {}
                }}
                onCancel={() => setShowNewHost(false)}
              />
            )}

            {showNewCred && (
              <NewCredentialForm
                onSubmit={async (data) => {
                  try {
                    await api.createCredential(data);
                    setShowNewCred(false);
                    fetchData();
                  } catch {}
                }}
                onCancel={() => setShowNewCred(false)}
              />
            )}
          </aside>

          <main className="space-y-6">
            {activeHost && (
              <div className="space-y-6">
                <div className="grid grid-cols-4 gap-4">
                  <StatusCard icon={Cpu} label="CPU Load" value="--" color="text-emerald-400" />
                  <StatusCard icon={Database} label="Memory" value="--" color="text-blue-400" />
                  <StatusCard icon={HardDrive} label="Storage" value="--" color="text-amber-400" />
                  <StatusCard icon={Activity} label="Status" value={hostStatus?.connection_ok ? "Online" : "Offline"} color={hostStatus?.connection_ok ? "text-emerald-400" : "text-rose-400"} />
                </div>

                <div className="bg-slate-800/50 border border-slate-700 rounded-3xl p-6">
                  <div className="flex gap-8 border-b border-slate-700 mb-6">
                    <TabButton active={activeTab === 'overview'} onClick={() => setActiveTab('overview')} label="Overview" />
                    <TabButton active={activeTab === 'terminal'} onClick={() => setActiveTab('terminal')} label="Terminal" />
                    <TabButton active={activeTab === 'audit'} onClick={() => setActiveTab('audit')} label="Audit" />
                    <TabButton active={activeTab === 'credentials'} onClick={() => setActiveTab('credentials')} label="Credentials" />
                  </div>

                  {activeTab === 'overview' && (
                    <div className="space-y-6">
                      <div className="flex items-center gap-3">
                        <input
                          type="text"
                          value={command}
                          onChange={e => setCommand(e.target.value)}
                          onKeyDown={e => e.key === 'Enter' && handleRunCommand()}
                          placeholder="Enter command (e.g. ls -la)..."
                          className="flex-1 bg-slate-950 border border-slate-700 rounded-xl py-3 px-4 text-sm font-mono focus:border-emerald-500 outline-none"
                        />
                        <button onClick={handleRunCommand} className="bg-emerald-600 text-white px-6 py-3 rounded-xl font-bold hover:bg-emerald-500 transition-all">
                          Run
                        </button>
                      </div>
                      <div className="flex justify-between items-center">
                        <h3 className="font-bold text-white">Recent Activity</h3>
                        <button onClick={() => { if (activeHostId) { fetchRuns(activeHostId); fetchHostStatus(activeHostId); } }} className="text-xs text-emerald-400 font-bold flex items-center gap-1 hover:underline">
                          <RefreshCw size={12} /> Refresh
                        </button>
                      </div>
                      <div className="space-y-3">
                        {runs.slice(0, 10).map(run => (
                          <div key={run.id} className="flex items-center justify-between p-4 bg-slate-800 rounded-2xl border border-slate-700/50">
                            <div className="flex items-center gap-4">
                              <div className={`p-2 rounded-lg ${run.status === 'completed' ? 'bg-emerald-500/10 text-emerald-500' : run.status === 'running' ? 'bg-blue-500/10 text-blue-400' : 'bg-rose-500/10 text-rose-500'}`}>
                                {run.status === 'completed' ? <CheckCircle size={16} /> : run.status === 'running' ? <Clock size={16} /> : <XCircle size={16} />}
                              </div>
                              <div>
                                <div className="text-sm font-mono text-slate-300">{run.command}</div>
                                <div className="text-[10px] text-slate-500 mt-1">{new Date(run.started_at).toLocaleString()}</div>
                              </div>
                            </div>
                            <div className="text-xs font-mono text-slate-500">Exit: {run.exit_code ?? '--'}</div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {activeTab === 'terminal' && (
                    <div className="space-y-4">
                      <div className="flex gap-3">
                        <button onClick={handleConnectTerminal} className="bg-emerald-600 text-white px-4 py-2 rounded-xl font-bold text-sm hover:bg-emerald-500 transition-all">
                          Connect Terminal
                        </button>
                        <button onClick={handleDisconnectTerminal} className="bg-slate-700 text-slate-300 px-4 py-2 rounded-xl font-bold text-sm hover:bg-slate-600 transition-all">
                          Disconnect
                        </button>
                      </div>
                      <div className="bg-slate-950 rounded-2xl p-6 border border-slate-800 font-mono text-sm h-[400px] overflow-y-auto">
                        {terminalOutput.length > 0 ? (
                          terminalOutput.map((line, i) => <div key={i} className="text-slate-400 whitespace-pre-wrap">{line}</div>)
                        ) : (
                          <>
                            {runs.map(run => (
                              <div key={run.id} className="mb-6 last:mb-0">
                                <div className="text-emerald-500 mb-2 flex items-center gap-2">
                                  <span className="opacity-50">$</span> {run.command}
                                </div>
                                <div className="text-slate-400 whitespace-pre-wrap pl-4 border-l border-slate-800">
                                  {run.stdout || run.stderr || 'No output'}
                                </div>
                              </div>
                            ))}
                            <div className="flex items-center gap-2 text-emerald-500">
                              <span className="opacity-50">$</span>
                              <div className="w-2 h-4 bg-emerald-500 animate-pulse"></div>
                            </div>
                          </>
                        )}
                      </div>
                    </div>
                  )}

                  {activeTab === 'audit' && (
                    <div className="space-y-6">
                      <div className="p-6 bg-amber-500/10 border border-amber-500/20 rounded-2xl flex gap-4 items-start">
                        <ShieldAlert className="text-amber-500 shrink-0" size={24} />
                        <div>
                          <h4 className="font-bold text-amber-500 mb-1">Audit Log</h4>
                          <p className="text-xs text-slate-400">Todos os comandos executados sao registrados para auditoria de seguranca.</p>
                        </div>
                      </div>
                      <div className="space-y-3">
                        {auditRecords.map(rec => (
                          <div key={rec.id} className="flex justify-between items-center p-4 bg-slate-800/40 rounded-xl border border-slate-800">
                            <div>
                              <div className="text-sm font-mono text-slate-300">{rec.command}</div>
                              <div className="text-[10px] text-slate-500 mt-1">
                                {new Date(rec.started_at).toLocaleString()} | Exit: {rec.exit_code}
                              </div>
                            </div>
                            <span className="text-[10px] font-mono px-2 py-1 bg-slate-900 rounded-md text-slate-500">
                              {rec.session_type}
                            </span>
                          </div>
                        ))}
                        {auditRecords.length === 0 && (
                          <div className="text-center text-slate-500 py-8">
                            <FileText size={32} className="mx-auto mb-3 opacity-30" />
                            <p className="text-sm">No audit records yet</p>
                          </div>
                        )}
                      </div>
                    </div>
                  )}

                  {activeTab === 'credentials' && (
                    <div className="space-y-4">
                      {credentials.map(cred => (
                        <div key={cred.id} className="flex justify-between items-center p-4 bg-slate-800/40 rounded-xl border border-slate-800">
                          <div className="flex items-center gap-3">
                            <Key size={16} className="text-slate-500" />
                            <div>
                              <div className="text-sm font-bold text-slate-300">{cred.name}</div>
                              <div className="text-[10px] text-slate-500">{cred.username} | {cred.auth_type}</div>
                            </div>
                          </div>
                          <button
                            onClick={async () => { try { await api.deleteCredential(cred.id); fetchData(); } catch {} }}
                            className="p-2 hover:bg-slate-700 rounded-lg text-slate-500 hover:text-rose-400 transition-all"
                          >
                            <Trash2 size={14} />
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            )}
            {!activeHost && (
              <div className="text-center py-20 text-slate-500">
                <Server size={48} className="mx-auto mb-4 opacity-20" />
                <p className="text-lg font-bold">Select a host or add a new one</p>
              </div>
            )}
          </main>
        </div>
      </div>
    </div>
  );
};

const StatusCard = ({ icon: Icon, label, value, color }: any) => (
  <div className="bg-slate-800/40 border border-slate-800 p-4 rounded-2xl">
    <div className="flex items-center gap-2 text-slate-500 mb-2">
      <Icon size={14} />
      <span className="text-[10px] font-bold uppercase">{label}</span>
    </div>
    <div className={`text-xl font-bold ${color}`}>{value}</div>
  </div>
);

const TabButton = ({ active, onClick, label }: any) => (
  <button
    onClick={onClick}
    className={`pb-4 text-sm font-bold transition-all border-b-2 ${
      active ? 'border-emerald-500 text-white' : 'border-transparent text-slate-500 hover:text-slate-400'
    }`}
  >
    {label}
  </button>
);

const NewHostForm = ({ credentials, onSubmit, onCancel }: { credentials: SSHCredential[]; onSubmit: (data: any) => void; onCancel: () => void }) => {
  const [form, setForm] = useState({ name: '', host: '', port: 22, username: '', credential_id: '' });
  return (
    <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50">
      <div className="bg-slate-800 border border-slate-700 rounded-3xl p-8 w-full max-w-md">
        <h2 className="text-xl font-bold text-white mb-6">Add Remote Host</h2>
        <div className="space-y-4">
          <input type="text" placeholder="Name" value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} className="w-full bg-slate-900 border border-slate-700 rounded-xl p-3 text-sm text-white" />
          <input type="text" placeholder="Host (IP or hostname)" value={form.host} onChange={e => setForm({ ...form, host: e.target.value })} className="w-full bg-slate-900 border border-slate-700 rounded-xl p-3 text-sm text-white" />
          <input type="number" placeholder="Port" value={form.port} onChange={e => setForm({ ...form, port: parseInt(e.target.value) || 22 })} className="w-full bg-slate-900 border border-slate-700 rounded-xl p-3 text-sm text-white" />
          <input type="text" placeholder="Username" value={form.username} onChange={e => setForm({ ...form, username: e.target.value })} className="w-full bg-slate-900 border border-slate-700 rounded-xl p-3 text-sm text-white" />
          <select value={form.credential_id} onChange={e => setForm({ ...form, credential_id: e.target.value })} className="w-full bg-slate-900 border border-slate-700 rounded-xl p-3 text-sm text-white">
            <option value="">No credential (use password/key path)</option>
            {credentials.map(c => <option key={c.id} value={c.id}>{c.name} ({c.username})</option>)}
          </select>
        </div>
        <div className="flex gap-3 mt-6">
          <button onClick={() => onSubmit(form)} className="flex-1 bg-emerald-600 text-white py-3 rounded-xl font-bold">Add Host</button>
          <button onClick={onCancel} className="flex-1 bg-slate-700 text-slate-300 py-3 rounded-xl font-bold">Cancel</button>
        </div>
      </div>
    </div>
  );
};

const NewCredentialForm = ({ onSubmit, onCancel }: { onSubmit: (data: any) => void; onCancel: () => void }) => {
  const [form, setForm] = useState({ name: '', auth_type: 'key', username: '', private_key: '', password: '' });
  return (
    <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50">
      <div className="bg-slate-800 border border-slate-700 rounded-3xl p-8 w-full max-w-md">
        <h2 className="text-xl font-bold text-white mb-6">Add SSH Credential</h2>
        <div className="space-y-4">
          <input type="text" placeholder="Name" value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} className="w-full bg-slate-900 border border-slate-700 rounded-xl p-3 text-sm text-white" />
          <select value={form.auth_type} onChange={e => setForm({ ...form, auth_type: e.target.value })} className="w-full bg-slate-900 border border-slate-700 rounded-xl p-3 text-sm text-white">
            <option value="key">Private Key</option>
            <option value="password">Password</option>
          </select>
          <input type="text" placeholder="Username" value={form.username} onChange={e => setForm({ ...form, username: e.target.value })} className="w-full bg-slate-900 border border-slate-700 rounded-xl p-3 text-sm text-white" />
          {form.auth_type === 'key' ? (
            <textarea placeholder="Paste private key..." value={form.private_key} onChange={e => setForm({ ...form, private_key: e.target.value })} className="w-full bg-slate-900 border border-slate-700 rounded-xl p-3 text-sm text-white h-24 font-mono" />
          ) : (
            <input type="password" placeholder="Password" value={form.password} onChange={e => setForm({ ...form, password: e.target.value })} className="w-full bg-slate-900 border border-slate-700 rounded-xl p-3 text-sm text-white" />
          )}
        </div>
        <div className="flex gap-3 mt-6">
          <button onClick={() => onSubmit(form)} className="flex-1 bg-emerald-600 text-white py-3 rounded-xl font-bold">Add Credential</button>
          <button onClick={onCancel} className="flex-1 bg-slate-700 text-slate-300 py-3 rounded-xl font-bold">Cancel</button>
        </div>
      </div>
    </div>
  );
};

export default RemoteOpsView;
