import React, { useState, useEffect } from 'react';
import { 
  ShieldCheck, 
  History, 
  Lock, 
  Settings, 
  Eye, 
  FileText, 
  AlertCircle, 
  CheckCircle, 
  XCircle,
  Clock,
  User,
  Cpu,
  Search,
  Filter,
  ArrowRight,
  ShieldAlert
} from 'lucide-react';
import { governanceApi as defaultApi, AuditLog, GlobalPolicy } from '../services/governance';

interface GovernanceViewProps {
  api?: typeof defaultApi;
}

const GovernanceView: React.FC<GovernanceViewProps> = ({ api = defaultApi }) => {
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [policies, setPolicies] = useState<GlobalPolicy[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'audit' | 'policies'>('audit');

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      const [ls, ps] = await Promise.all([
        api.getAuditLogs(),
        api.getPolicies()
      ]);
      setLogs(ls);
      setPolicies(ps);
    } catch (error) {
      console.error('Error fetching governance data:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleToggle = async (id: string) => {
    try {
      await api.togglePolicy(id);
      fetchData();
    } catch (error) {
      console.error('Error toggling policy:', error);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full text-slate-400 bg-slate-50">
        <div data-testid="loading-spinner" className="animate-spin rounded-full h-8 w-8 border-b-2 border-slate-900"></div>
      </div>
    );
  }

  return (
    <div className="p-8 h-full overflow-y-auto bg-slate-50 text-slate-900 font-sans">
      <div className="max-w-6xl mx-auto">
        <header className="mb-10 flex justify-between items-start">
          <div>
            <div className="flex items-center gap-3 mb-2">
              <div className="p-2 bg-slate-900 rounded-xl text-white shadow-lg">
                <ShieldCheck size={24} />
              </div>
              <h1 className="text-3xl font-bold tracking-tight">Governance & Audit</h1>
            </div>
            <p className="text-slate-500 font-medium">Controle de conformidade, trilha de auditoria e políticas globais do sistema.</p>
          </div>
          <div className="flex gap-3">
            <div className="bg-white border border-slate-200 px-6 py-3 rounded-2xl flex items-center gap-3 shadow-sm">
              <div className="w-2 h-2 bg-emerald-500 rounded-full animate-pulse"></div>
              <span className="text-sm font-bold text-slate-700">Audit Active</span>
            </div>
          </div>
        </header>

        {/* Tabs */}
        <div className="mb-8">
          <div className="flex gap-8 border-b border-slate-200">
            <TabButton active={activeTab === 'audit'} onClick={() => setActiveTab('audit')} label="Audit Trail" icon={History} />
            <TabButton active={activeTab === 'policies'} onClick={() => setActiveTab('policies')} label="Policy Engine" icon={Settings} />
          </div>
        </div>

        <div className="grid grid-cols-1 gap-8">
          {activeTab === 'audit' && (
            <div className="bg-white border border-slate-200 rounded-3xl overflow-hidden shadow-sm">
              <div className="p-6 border-b border-slate-100 flex justify-between items-center bg-slate-50/50">
                <div className="flex items-center gap-4">
                  <div className="relative">
                    <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" size={14} />
                    <input 
                      type="text" 
                      placeholder="Filter by action or actor..." 
                      className="bg-white border border-slate-200 rounded-xl py-2 pl-10 pr-4 text-xs w-64 focus:border-slate-900 outline-none transition-all"
                    />
                  </div>
                  <button className="flex items-center gap-2 text-xs font-bold text-slate-500 hover:text-slate-900">
                    <Filter size={14} /> More Filters
                  </button>
                </div>
                <button className="text-xs font-bold text-slate-400 hover:text-slate-600">Export CSV</button>
              </div>
              <div className="divide-y divide-slate-100">
                {(logs || []).length === 0 ? (
                  <div className="p-20 text-center text-slate-400">
                    <FileText size={48} className="mx-auto mb-4 opacity-10" />
                    <p>No audit logs found.</p>
                  </div>
                ) : (
                  (logs || []).map(log => (
                    <AuditLogRow key={log.id} log={log} />
                  ))
                )}
              </div>
            </div>
          )}

          {activeTab === 'policies' && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {(policies || []).map(policy => (
                <PolicyCard key={policy.id} policy={policy} onToggle={() => handleToggle(policy.id)} />
              ))}
              <div className="border-2 border-dashed border-slate-200 rounded-3xl p-8 flex flex-col items-center justify-center text-slate-400 hover:border-slate-400 hover:text-slate-600 transition-all cursor-pointer bg-white/50">
                <Settings size={32} className="mb-4 opacity-20" />
                <span className="font-bold text-sm">Create New Policy</span>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

const TabButton = ({ active, onClick, label, icon: Icon }: any) => (
  <button 
    onClick={onClick}
    className={`pb-4 text-sm font-bold transition-all border-b-2 flex items-center gap-2 ${
      active ? 'border-slate-900 text-slate-900' : 'border-transparent text-slate-400 hover:text-slate-600'
    }`}
  >
    <Icon size={16} />
    {label}
  </button>
);

const AuditLogRow = ({ log }: { log: AuditLog }) => (
  <div className="p-5 hover:bg-slate-50 transition-all flex items-center justify-between group">
    <div className="flex items-center gap-6">
      <div className={`p-2.5 rounded-xl ${
        log.status === 'success' ? 'bg-emerald-50 text-emerald-600' : 'bg-rose-50 text-rose-600'
      }`}>
        {log.status === 'success' ? <CheckCircle size={18} /> : <XCircle size={18} />}
      </div>
      <div>
        <div className="flex items-center gap-2 mb-1">
          <span className="font-bold text-sm text-slate-900">{log.action.replace(/_/g, ' ')}</span>
          <ArrowRight size={12} className="text-slate-300" />
          <span className="text-xs font-mono text-slate-500 bg-slate-100 px-2 py-0.5 rounded uppercase">{log.resource_type}</span>
        </div>
        <div className="flex items-center gap-3 text-[10px] text-slate-400 font-bold uppercase tracking-wider">
          <span className="flex items-center gap-1"><User size={10} /> {log.actor_type}:{log.actor_id.slice(0, 8)}</span>
          <span>•</span>
          <span className="flex items-center gap-1"><Clock size={10} /> {new Date(log.created_at).toLocaleString()}</span>
          {log.ip_address && (
            <>
              <span>•</span>
              <span>{log.ip_address}</span>
            </>
          )}
        </div>
      </div>
    </div>
    <button className="opacity-0 group-hover:opacity-100 p-2 text-slate-400 hover:text-slate-900 transition-all">
      <Eye size={18} />
    </button>
  </div>
);

const PolicyCard = ({ policy, onToggle }: { policy: GlobalPolicy, onToggle: () => void }) => (
  <div className={`bg-white border p-8 rounded-3xl transition-all shadow-sm ${
    policy.is_active ? 'border-indigo-100 shadow-indigo-100/20' : 'border-slate-200 grayscale opacity-60'
  }`}>
    <div className="flex justify-between items-start mb-6">
      <div className={`p-3 rounded-2xl ${policy.is_active ? 'bg-indigo-600 text-white' : 'bg-slate-200 text-slate-500'}`}>
        <Lock size={24} />
      </div>
      <button 
        onClick={onToggle}
        className={`relative w-12 h-6 rounded-full transition-all ${
          policy.is_active ? 'bg-indigo-600' : 'bg-slate-300'
        }`}
      >
        <div className={`absolute top-1 w-4 h-4 bg-white rounded-full transition-all ${
          policy.is_active ? 'left-7' : 'left-1'
        }`}></div>
      </button>
    </div>
    <div className="mb-6">
      <h3 className="font-bold text-lg text-slate-900 mb-2">{policy.name}</h3>
      <p className="text-sm text-slate-500 leading-relaxed">{policy.description || 'Global rule affecting system behavior.'}</p>
    </div>
    <div className="flex items-center gap-2 text-[10px] font-black text-indigo-600 bg-indigo-50 px-3 py-1.5 rounded-full w-fit uppercase tracking-widest">
      <ShieldAlert size={12} /> {policy.scope} scope
    </div>
  </div>
);

export default GovernanceView;
