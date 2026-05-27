import React, { useState, useEffect } from 'react';
import { 
  Activity, 
  Cpu, 
  Database, 
  Zap, 
  Shield, 
  Users, 
  TrendingUp, 
  BarChart3, 
  AlertCircle, 
  CheckCircle, 
  ArrowUpRight, 
  ArrowDownRight,
  Clock,
  Terminal,
  Globe,
  Monitor
} from 'lucide-react';
import { observabilityApi as defaultObsApi, SystemMetric, AgentMetric } from '../services/observability';

// Inline org/budget API calls for the command center
const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";
async function fetchJson<T>(path: string): Promise<T> {
  const r = await fetch(`${API_BASE}${path}`);
  if (!r.ok) return [] as unknown as T;
  return r.json();
}

interface CommandCenterViewProps {
  api?: typeof defaultObsApi;
}

interface SummaryData {
  orgCount: number;
  deptCount: number;
  agentCount: number;
  teamCount: number;
  tokenBurn: number;
  incidents: number;
  pendingApprovals: number;
  policyCount: number;
}

const CommandCenterView: React.FC<CommandCenterViewProps> = ({ api = defaultObsApi }) => {
  const [sysMetrics, setSysMetrics] = useState<SystemMetric[]>([]);
  const [agentMetrics, setAgentMetrics] = useState<AgentMetric[]>([]);
  const [summary, setSummary] = useState<SummaryData>({
    orgCount: 0, deptCount: 0, agentCount: 0, teamCount: 0,
    tokenBurn: 0, incidents: 0, pendingApprovals: 0, policyCount: 0
  });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 10000);
    return () => clearInterval(interval);
  }, []);

  const fetchData = async () => {
    try {
      const [sys, agents, orgs, incidents, approvals, policies] = await Promise.all([
        api.getSystemMetrics(),
        api.getAgentMetrics(),
        fetchJson<any[]>("/api/organizations"),
        fetchJson<any[]>("/api/cyber/incidents"),
        fetchJson<any[]>("/api/human-approval/pending-approvals"),
        fetchJson<any[]>("/api/policy/rules"),
      ]);
      setSysMetrics(sys);
      setAgentMetrics(agents);

      // Flatten org data
      let depts = 0, teams = 0, agentTotal = 0;
      for (const org of orgs) {
        depts += (org.departments || []).length;
        for (const d of (org.departments || [])) {
          teams += (d.teams || []).length;
          for (const t of (d.teams || [])) {
            agentTotal += (t.agents || []).length;
          }
        }
      }

      setSummary({
        orgCount: orgs.length,
        deptCount: depts,
        agentCount: agentTotal,
        teamCount: teams,
        tokenBurn: agents.reduce((sum: number, a: any) => sum + (a.tokens_used || 0), 0),
        incidents: (incidents || []).length,
        pendingApprovals: (approvals || []).length,
        policyCount: (policies || []).length,
      });
    } catch (error) {
      console.error('Error fetching metrics:', error);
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

  const formatNumber = (n: number) => {
    if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
    if (n >= 1_000) return `${(n / 1_000).toFixed(1)}K`;
    return String(n);
  };

  return (
    <div className="p-8 h-full overflow-y-auto bg-slate-950 text-slate-300 font-sans selection:bg-indigo-500/30">
      <div className="max-w-[1600px] mx-auto">
        {/* Header */}
        <header className="mb-10 flex flex-col md:flex-row justify-between items-start md:items-end gap-6">
          <div>
            <div className="flex items-center gap-3 mb-2">
              <div className="p-2 bg-indigo-500/10 rounded-lg text-indigo-400 border border-indigo-500/20">
                <Activity size={24} className="animate-pulse" />
              </div>
              <h1 className="text-3xl font-black text-white tracking-tighter uppercase italic">Command Center</h1>
            </div>
            <p className="text-slate-500 text-xs font-mono uppercase tracking-[0.2em]">Real-time Autonomous Enterprise Surveillance</p>
          </div>
          
          <div className="flex items-center gap-6">
            <div className="text-right">
              <div className="text-[10px] text-slate-500 uppercase font-black mb-1">System Status</div>
              <div className="flex items-center gap-2 text-emerald-400 font-bold text-sm bg-emerald-400/5 px-4 py-1.5 rounded-full border border-emerald-400/20">
                <CheckCircle size={14} /> OPERATIONAL
              </div>
            </div>
            <div className="h-10 w-px bg-slate-800"></div>
            <div className="text-right">
              <div className="text-[10px] text-slate-500 uppercase font-black mb-1">Active Agents</div>
              <div className="text-2xl font-black text-white">{summary.agentCount}</div>
            </div>
          </div>
        </header>

        {/* Top Metrics Row - REAL DATA */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
          <MetricCard icon={Users} label="Total Agents" value={String(summary.agentCount)} sub={`${summary.teamCount} teams`} color="text-blue-400" />
          <MetricCard icon={Database} label="Token Usage" value={formatNumber(summary.tokenBurn)} sub="All agents" color="text-amber-400" />
          <MetricCard icon={Shield} label="Incidents" value={String(summary.incidents)} sub="Open" color="text-rose-400" />
          <MetricCard icon={Zap} label="Pending Approvals" value={String(summary.pendingApprovals)} sub="Awaiting Human" color="text-indigo-400" />
        </div>

        {/* Main Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          {/* Charts Area */}
          <div className="lg:col-span-2 space-y-8">
            {/* Organization Summary */}
            <div className="bg-slate-900/50 border border-slate-800 rounded-[2rem] p-8">
              <h3 className="text-sm font-black text-white uppercase tracking-widest flex items-center gap-3 mb-8">
                <TrendingUp size={18} className="text-indigo-500" /> Organization Overview
              </h3>
              <div className="grid grid-cols-4 gap-6">
                <div className="text-center">
                  <div className="text-4xl font-black text-white">{summary.orgCount}</div>
                  <div className="text-[10px] text-slate-500 uppercase font-bold tracking-widest mt-2">Organizations</div>
                </div>
                <div className="text-center">
                  <div className="text-4xl font-black text-white">{summary.deptCount}</div>
                  <div className="text-[10px] text-slate-500 uppercase font-bold tracking-widest mt-2">Departments</div>
                </div>
                <div className="text-center">
                  <div className="text-4xl font-black text-white">{summary.teamCount}</div>
                  <div className="text-[10px] text-slate-500 uppercase font-bold tracking-widest mt-2">Teams</div>
                </div>
                <div className="text-center">
                  <div className="text-4xl font-black text-white">{summary.agentCount}</div>
                  <div className="text-[10px] text-slate-500 uppercase font-bold tracking-widest mt-2">Agents</div>
                </div>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
              {/* System Metrics */}
              <div className="bg-slate-900/50 border border-slate-800 rounded-[2rem] p-8">
                <h3 className="text-xs font-black text-slate-500 uppercase tracking-[0.2em] mb-6">System Metrics</h3>
                <div className="space-y-4">
                  {sysMetrics.length === 0 ? (
                    <p className="text-slate-600 text-xs">No system metrics recorded yet. Metrics will populate as the system runs.</p>
                  ) : (
                    sysMetrics.slice(0, 5).map((m, i) => (
                      <div key={m.id || i} className="flex justify-between items-center text-xs">
                        <span className="text-slate-400 font-mono">{m.metric_name}</span>
                        <span className="text-white font-bold">{typeof m.value === 'number' ? m.value.toFixed(1) : m.value}</span>
                      </div>
                    ))
                  )}
                </div>
              </div>

              {/* Policy & Governance */}
              <div className="bg-slate-900/50 border border-slate-800 rounded-[2rem] p-8">
                <h3 className="text-xs font-black text-slate-500 uppercase tracking-[0.2em] mb-6">Governance</h3>
                <div className="space-y-6">
                  <div className="flex justify-between items-center">
                    <span className="text-xs text-slate-400">Active Policies</span>
                    <span className="text-lg font-black text-white">{summary.policyCount}</span>
                  </div>
                  <div className="flex justify-between items-center">
                    <span className="text-xs text-slate-400">Open Incidents</span>
                    <span className="text-lg font-black text-white">{summary.incidents}</span>
                  </div>
                  <div className="flex justify-between items-center">
                    <span className="text-xs text-slate-400">Pending Human Actions</span>
                    <span className="text-lg font-black text-white">{summary.pendingApprovals}</span>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Right Sidebar: Agent Performance - REAL DATA */}
          <div className="space-y-8">
            <div className="bg-indigo-600 rounded-[2.5rem] p-8 text-white shadow-2xl shadow-indigo-500/20 relative overflow-hidden group">
               <div className="absolute top-0 right-0 p-8 opacity-10 group-hover:rotate-12 transition-transform">
                 <Zap size={120} />
               </div>
               <h3 className="text-lg font-black italic uppercase tracking-tighter mb-2">Enterprise Scale</h3>
               <div className="text-5xl font-black mb-4">{summary.orgCount > 0 ? 'LIVE' : 'INIT'}</div>
               <div className="flex items-center gap-2 text-indigo-100 text-xs font-bold uppercase tracking-widest">
                 <ArrowUpRight size={14} /> {summary.deptCount} depts · {summary.agentCount} agents
               </div>
            </div>

            <div className="bg-slate-900/50 border border-slate-800 rounded-[2rem] p-8">
              <h3 className="text-sm font-black text-white uppercase tracking-widest mb-8 flex items-center gap-3">
                <Users size={18} className="text-slate-400" /> Agent Metrics
              </h3>
              <div className="space-y-6">
                {agentMetrics.length === 0 ? (
                  <p className="text-slate-600 text-xs">No agent metrics yet. Agents will generate metrics as they execute tasks.</p>
                ) : (
                  agentMetrics.slice(0, 4).map((a, i) => (
                    <div key={a.id || i} className="flex items-center justify-between">
                      <div className="flex items-center gap-3">
                        <div className="w-8 h-8 rounded-xl bg-slate-800 flex items-center justify-center text-slate-500">
                          <Monitor size={14} />
                        </div>
                        <div>
                          <div className="text-xs font-bold text-white">{a.agent_id?.slice(0, 12) || 'Agent'}</div>
                          <div className="text-[10px] text-slate-600 font-mono">{a.metric_name}</div>
                        </div>
                      </div>
                      <div className="text-[10px] font-black px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-500">
                        {typeof a.value === 'number' ? a.value.toFixed(1) : a.value}
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

const MetricCard = ({ icon: Icon, label, value, sub, color }: any) => (
  <div className="bg-slate-900/50 border border-slate-800 p-6 rounded-[2rem] hover:border-slate-700 transition-all group">
    <div className="flex justify-between items-start mb-6">
      <div className={`p-3 rounded-2xl bg-slate-950 border border-slate-800 group-hover:scale-110 transition-transform ${color}`}>
        <Icon size={20} />
      </div>
    </div>
    <div>
      <div className="text-3xl font-black text-white mb-1">{value}</div>
      <div className="flex items-center justify-between">
        <span className="text-[10px] font-black text-slate-500 uppercase tracking-widest">{label}</span>
        <span className="text-[10px] text-slate-600 font-mono">{sub}</span>
      </div>
    </div>
  </div>
);

export default CommandCenterView;
