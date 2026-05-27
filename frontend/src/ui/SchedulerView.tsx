import React, { useState, useEffect } from 'react';
import { 
  Calendar, 
  Clock, 
  Play, 
  Pause, 
  CheckCircle, 
  AlertCircle, 
  Plus, 
  Terminal,
  Activity,
  History
} from 'lucide-react';
import { schedulerApi, ScheduledJob, JobExecution, SchedulerDashboard } from '../services/scheduler';

const SchedulerView: React.FC = () => {
  const [dashboard, setDashboard] = useState<SchedulerDashboard | null>(null);
  const [jobs, setJobs] = useState<ScheduledJob[]>([]);
  const [executions, setExecutions] = useState<JobExecution[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'jobs' | 'history'>('jobs');

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      const [db, nextJobs, nextExecs] = await Promise.all([
        schedulerApi.getDashboard(),
        schedulerApi.getJobs(),
        schedulerApi.getExecutions()
      ]);
      setDashboard(db);
      setJobs(nextJobs);
      setExecutions(nextExecs);
    } catch (error) {
      console.error('Error fetching scheduler data:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleTriggerJob = async (id: string) => {
    try {
      await schedulerApi.triggerJob(id);
      fetchData();
    } catch (error) {
      console.error('Error triggering job:', error);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full">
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
              <div className="p-2 bg-indigo-600 rounded-lg text-white">
                <Calendar size={24} />
              </div>
              <h1 className="text-3xl font-bold text-slate-900">Scheduler & Crons</h1>
            </div>
            <p className="text-slate-500">Agendamento de workflows, tarefas recorrentes e monitoramento de jobs.</p>
          </div>
          <button className="bg-slate-900 text-white px-6 py-3 rounded-2xl font-bold flex items-center gap-2 hover:bg-slate-800 transition-all shadow-lg shadow-slate-900/20">
            <Plus size={20} />
            Novo Job
          </button>
        </header>

        <div className="grid grid-cols-1 md:grid-cols-4 gap-6 mb-10">
          <StatCard label="Total de Jobs" value={dashboard?.total_jobs || 0} icon={Activity} color="slate" />
          <StatCard label="Jobs Ativos" value={dashboard?.active_jobs || 0} icon={Clock} color="indigo" />
          <StatCard label="Execuções Hoje" value={dashboard?.executions_today || 0} icon={CheckCircle} color="emerald" />
          <StatCard label="Falhas Hoje" value={dashboard?.failed_executions_today || 0} icon={AlertCircle} color="rose" />
        </div>

        <div className="flex gap-4 mb-8 border-b border-slate-200">
          <button 
            onClick={() => setActiveTab('jobs')}
            className={`px-6 py-3 font-bold transition-all border-b-2 ${
              activeTab === 'jobs' ? 'border-indigo-600 text-indigo-600' : 'border-transparent text-slate-500 hover:text-slate-700'
            }`}
          >
            Jobs Agendados
          </button>
          <button 
            onClick={() => setActiveTab('history')}
            className={`px-6 py-3 font-bold transition-all border-b-2 ${
              activeTab === 'history' ? 'border-indigo-600 text-indigo-600' : 'border-transparent text-slate-500 hover:text-slate-700'
            }`}
          >
            Histórico de Execução
          </button>
        </div>

        <div className="space-y-6">
          {activeTab === 'jobs' && (
            jobs.length === 0 ? (
              <EmptyState icon={Clock} message="Nenhum job agendado." />
            ) : (
              <div className="grid gap-4">
                {jobs.map(job => (
                  <div key={job.id} className="bg-white border border-slate-200 rounded-3xl p-6 hover:shadow-xl hover:shadow-indigo-500/5 transition-all group">
                    <div className="flex justify-between items-center">
                      <div className="flex items-center gap-4">
                        <div className={`p-3 rounded-2xl ${
                          job.status === 'active' ? 'bg-indigo-50 text-indigo-600' : 'bg-slate-100 text-slate-400'
                        }`}>
                          <Calendar size={20} />
                        </div>
                        <div>
                          <h3 className="font-bold text-lg text-slate-900">{job.name}</h3>
                          <div className="flex items-center gap-4 text-xs text-slate-500 mt-1">
                            <span className="flex items-center gap-1"><Clock size={12} /> {job.cron_expression || `${job.interval_seconds}s interval`}</span>
                            {job.next_run_at && <span>Próxima: {new Date(job.next_run_at).toLocaleString()}</span>}
                          </div>
                        </div>
                      </div>
                      <div className="flex items-center gap-3">
                        <span className={`px-3 py-1 rounded-full text-[10px] font-bold uppercase ${
                          job.status === 'active' ? 'bg-emerald-100 text-emerald-700' : 'bg-slate-100 text-slate-500'
                        }`}>
                          {job.status}
                        </span>
                        <button 
                          onClick={() => handleTriggerJob(job.id)}
                          aria-label="Executar Job"
                          className="p-2 bg-slate-900 text-white rounded-xl hover:bg-slate-800 transition-all opacity-0 group-hover:opacity-100"
                        >
                          <Play size={16} fill="currentColor" />
                        </button>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )
          )}

          {activeTab === 'history' && (
            executions.length === 0 ? (
              <EmptyState icon={History} message="Nenhuma execução registrada." />
            ) : (
              <div className="bg-white border border-slate-200 rounded-3xl overflow-hidden shadow-sm">
                <table className="w-full text-left">
                  <thead className="bg-slate-50 text-slate-500 text-xs uppercase font-bold border-b border-slate-200">
                    <tr>
                      <th className="px-6 py-4">Job</th>
                      <th className="px-6 py-4">Status</th>
                      <th className="px-6 py-4">Início</th>
                      <th className="px-6 py-4">Duração</th>
                      <th className="px-6 py-4">Ação</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 text-sm">
                    {executions.map(exec => (
                      <tr key={exec.id} className="hover:bg-slate-50/50 transition-all">
                        <td className="px-6 py-4 font-medium text-slate-900">{jobs.find(j => j.id === exec.job_id)?.name || 'Unknown'}</td>
                        <td className="px-6 py-4">
                          <span className={`flex items-center gap-1 font-bold ${
                            exec.status === 'success' ? 'text-emerald-600' : exec.status === 'failed' ? 'text-rose-600' : 'text-amber-600'
                          }`}>
                            {exec.status === 'success' ? <CheckCircle size={14} /> : exec.status === 'failed' ? <AlertCircle size={14} /> : <Activity size={14} className="animate-pulse" />}
                            {exec.status.toUpperCase()}
                          </span>
                        </td>
                        <td className="px-6 py-4 text-slate-500">{exec.started_at ? new Date(exec.started_at).toLocaleString() : '-'}</td>
                        <td className="px-6 py-4 text-slate-500">
                          {exec.finished_at && exec.started_at 
                            ? `${((new Date(exec.finished_at).getTime() - new Date(exec.started_at).getTime()) / 1000).toFixed(1)}s`
                            : '-'}
                        </td>
                        <td className="px-6 py-4">
                          <button className="text-indigo-600 hover:text-indigo-800 font-bold">Logs</button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )
          )}
        </div>
      </div>
    </div>
  );
};

const StatCard = ({ label, value, icon: Icon, color }: any) => (
  <div className="bg-white border border-slate-200 rounded-3xl p-6 flex items-center gap-4 shadow-sm">
    <div className={`p-4 bg-${color}-50 rounded-2xl text-${color}-600`}>
      <Icon size={24} />
    </div>
    <div>
      <p className="text-sm text-slate-500 font-medium">{label}</p>
      <p className="text-3xl font-bold text-slate-900">{value}</p>
    </div>
  </div>
);

const EmptyState = ({ icon: Icon, message }: any) => (
  <div className="text-center py-20 bg-white rounded-3xl border border-dashed border-slate-300">
    <Icon className="mx-auto text-slate-300 mb-4" size={48} />
    <p className="text-slate-500 text-lg">{message}</p>
  </div>
);

export default SchedulerView;
