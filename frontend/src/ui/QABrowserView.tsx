import React, { useState, useEffect } from 'react';
import { 
  Monitor, 
  Play, 
  CheckCircle, 
  XCircle, 
  Clock, 
  Image as ImageIcon, 
  FileText, 
  Plus,
  ExternalLink,
  ChevronRight,
  Zap
} from 'lucide-react';
import { qaApi as defaultApi, BrowserTestPlan, BrowserTestRun, BrowserArtifact } from '../services/qaBrowser';

interface QABrowserViewProps {
  api?: typeof defaultApi;
}

const QABrowserView: React.FC<QABrowserViewProps> = ({ api = defaultApi }) => {
  const [plans, setPlans] = useState<BrowserTestPlan[]>([]);
  const [activePlanId, setActivePlanId] = useState<string | null>(null);
  const [runs, setRuns] = useState<BrowserTestRun[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'runs' | 'artifacts'>('runs');

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      const ps = await api.getPlans();
      setPlans(ps);
      if (ps.length > 0 && !activePlanId) {
        setActivePlanId(ps[0].id);
      }
    } catch (error) {
      console.error('Error fetching QA data:', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (activePlanId) {
      fetchRuns(activePlanId);
    }
  }, [activePlanId]);

  const fetchRuns = async (planId: string) => {
    try {
      const rs = await api.getRuns(planId);
      setRuns(rs);
    } catch (error) {
      console.error('Error fetching runs:', error);
    }
  };

  const handleRun = async (id: string) => {
    try {
      await api.triggerRun(id);
      fetchRuns(id);
    } catch (error) {
      console.error('Error triggering run:', error);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full text-slate-400">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-emerald-500"></div>
      </div>
    );
  }

  return (
    <div className="p-8 h-full overflow-y-auto bg-slate-50">
      <div className="max-w-6xl mx-auto">
        <header className="mb-10 flex justify-between items-start">
          <div>
            <div className="flex items-center gap-3 mb-2">
              <div className="p-2 bg-emerald-600 rounded-lg text-white">
                <Monitor size={24} />
              </div>
              <h1 className="text-3xl font-bold text-slate-900">QA Browser Dashboard</h1>
            </div>
            <p className="text-slate-500">Monitoramento de testes automatizados em ambiente real via Chromium & Playwright.</p>
          </div>
          <button className="bg-slate-900 text-white px-6 py-3 rounded-2xl font-bold flex items-center gap-2 hover:bg-slate-800 transition-all shadow-lg shadow-slate-900/20">
            <Plus size={20} />
            Novo Plano de Teste
          </button>
        </header>

        <div className="grid grid-cols-1 lg:grid-cols-[300px_1fr] gap-8">
          <aside className="space-y-4">
            <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-4 px-2">Planos de Teste</h2>
            {plans.map(plan => (
              <button
                key={plan.id}
                onClick={() => setActivePlanId(plan.id)}
                className={`w-full text-left p-4 rounded-2xl transition-all border ${
                  activePlanId === plan.id 
                    ? 'bg-emerald-50 border-emerald-200 text-emerald-700' 
                    : 'bg-white border-slate-200 text-slate-600 hover:border-emerald-200'
                }`}
              >
                <div className="flex items-center gap-3 mb-1">
                  <FileText size={16} />
                  <span className="font-bold truncate">{plan.name}</span>
                </div>
                <div className="text-[10px] opacity-70 flex items-center gap-1">
                  <ExternalLink size={10} /> {plan.target_url}
                </div>
              </button>
            ))}
          </aside>

          <main className="space-y-6">
            {activePlanId && (
              <div className="bg-white border border-slate-200 rounded-3xl p-6 mb-6 shadow-sm">
                <div className="flex justify-between items-start mb-6">
                  <div>
                    <h2 className="text-xl font-bold text-slate-900">
                      {plans.find(p => p.id === activePlanId)?.name}
                    </h2>
                    <p className="text-sm text-slate-500 mt-1">
                      Target: {plans.find(p => p.id === activePlanId)?.target_url}
                    </p>
                  </div>
                  <button 
                    onClick={() => handleRun(activePlanId)}
                    className="bg-emerald-500 text-white px-6 py-2 rounded-xl font-bold flex items-center gap-2 hover:bg-emerald-600 transition-all"
                  >
                    <Play size={16} fill="currentColor" />
                    Executar Agora
                  </button>
                </div>

                <div className="flex gap-4 border-b border-slate-100">
                  <button 
                    onClick={() => setActiveTab('runs')}
                    className={`px-4 py-3 text-sm font-bold transition-all border-b-2 ${
                      activeTab === 'runs' ? 'border-emerald-600 text-emerald-600' : 'border-transparent text-slate-400'
                    }`}
                  >
                    Histórico de Runs
                  </button>
                  <button 
                    onClick={() => setActiveTab('artifacts')}
                    className={`px-4 py-3 text-sm font-bold transition-all border-b-2 ${
                      activeTab === 'artifacts' ? 'border-emerald-600 text-emerald-600' : 'border-transparent text-slate-400'
                    }`}
                  >
                    Evidências & Screenshots
                  </button>
                </div>

                <div className="mt-6">
                  {activeTab === 'runs' && (
                    <div className="space-y-4">
                      {runs.length === 0 ? (
                        <div className="text-center py-10 text-slate-400 italic">Nenhuma execução encontrada.</div>
                      ) : (
                        runs.map(run => (
                          <div key={run.id} className="flex items-center justify-between p-4 bg-slate-50 rounded-2xl border border-slate-100 group hover:border-emerald-200 transition-all">
                            <div className="flex items-center gap-4">
                              <div className={`p-2 rounded-lg ${
                                run.status === 'passed' ? 'bg-emerald-100 text-emerald-600' : 
                                run.status === 'failed' ? 'bg-rose-100 text-rose-600' : 'bg-amber-100 text-amber-600'
                              }`}>
                                {run.status === 'passed' ? <CheckCircle size={18} /> : 
                                 run.status === 'failed' ? <XCircle size={18} /> : <Clock size={18} />}
                              </div>
                              <div>
                                <div className="font-bold text-slate-900 flex items-center gap-2">
                                  Run #{run.id.slice(0, 8)}
                                  <span className={`text-[10px] px-2 py-0.5 rounded-full uppercase ${
                                    run.status === 'passed' ? 'bg-emerald-500 text-white' : 'bg-slate-400 text-white'
                                  }`}>
                                    {run.status}
                                  </span>
                                </div>
                                <p className="text-xs text-slate-500 mt-1">
                                  {run.started_at ? new Date(run.started_at).toLocaleString() : 'Pending'}
                                </p>
                              </div>
                            </div>
                            <button className="p-2 text-slate-400 hover:text-emerald-600 opacity-0 group-hover:opacity-100 transition-all">
                              <ChevronRight size={20} />
                            </button>
                          </div>
                        ))
                      )}
                    </div>
                  )}

                  {activeTab === 'artifacts' && (
                    <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
                      <div className="aspect-video bg-slate-100 rounded-2xl flex flex-col items-center justify-center gap-2 border-2 border-dashed border-slate-200 text-slate-400">
                        <ImageIcon size={32} />
                        <span className="text-[10px] font-bold uppercase">Nenhum Artefato</span>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )}
          </main>
        </div>
      </div>
    </div>
  );
};

export default QABrowserView;
