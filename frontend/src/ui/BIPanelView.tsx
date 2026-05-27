import React, { useState, useEffect } from 'react';
import { 
  TrendingUp, 
  Lightbulb, 
  Target, 
  Zap, 
  BarChart3, 
  PieChart, 
  TrendingDown, 
  AlertCircle, 
  CheckCircle, 
  ArrowUpRight, 
  ArrowDownRight,
  Clock,
  Sparkles,
  ChevronRight,
  ShieldCheck,
  Briefcase
} from 'lucide-react';
import { biApi as defaultApi, FinancialForecast, BusinessInsight } from '../services/bi';

interface BIPanelViewProps {
  api?: typeof defaultApi;
}

const BIPanelView: React.FC<BIPanelViewProps> = ({ api = defaultApi }) => {
  const [forecasts, setForecasts] = useState<FinancialForecast[]>([]);
  const [insights, setInsights] = useState<BusinessInsight[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      const [fs, ins] = await Promise.all([
        api.getForecasts(),
        api.getInsights()
      ]);
      setForecasts(fs);
      setInsights(ins);
    } catch (error) {
      console.error('Error fetching BI data:', error);
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full text-slate-400 bg-white">
        <div data-testid="loading-spinner" className="animate-spin rounded-full h-8 w-8 border-b-2 border-indigo-600"></div>
      </div>
    );
  }

  return (
    <div className="p-8 h-full overflow-y-auto bg-slate-50 text-slate-900 font-sans">
      <div className="max-w-6xl mx-auto">
        <header className="mb-10 flex justify-between items-end">
          <div>
            <div className="flex items-center gap-3 mb-2">
              <div className="p-2 bg-indigo-600 rounded-xl text-white shadow-lg shadow-indigo-100">
                <Sparkles size={24} />
              </div>
              <h1 className="text-3xl font-bold tracking-tight">AI Business Intelligence</h1>
            </div>
            <p className="text-slate-500 font-medium">Insights estratégicos e projeções financeiras geradas autonomamente.</p>
          </div>
          <div className="flex gap-4">
            <button className="flex items-center gap-2 text-xs font-bold bg-white border border-slate-200 px-6 py-3 rounded-2xl hover:bg-slate-50 transition-all">
              <BarChart3 size={16} /> Raw Export
            </button>
          </div>
        </header>

        {/* Forecast Section */}
        <section className="mb-12">
           <h3 className="text-xs font-black text-slate-400 uppercase tracking-widest mb-6 flex items-center gap-2">
             <TrendingUp size={14} /> Financial Projection (Next 4 Weeks)
           </h3>
           <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
             <div className="lg:col-span-3 bg-white border border-slate-200 p-8 rounded-[2rem] shadow-sm">
                {forecasts.length === 0 ? (
                  <div className="py-16 text-center">
                    <TrendingUp size={48} className="mx-auto mb-4 text-slate-200" />
                    <p className="text-slate-400 font-bold text-sm mb-2">No Financial Projections Yet</p>
                    <p className="text-slate-400 text-xs">Forecasts will appear once the system has enough token usage data to generate predictions.</p>
                  </div>
                ) : (
                  <>
                    <div className="flex justify-between items-center mb-8">
                      <div>
                        <div className="text-3xl font-bold">{(forecasts[0].estimated_tokens / 1_000_000).toFixed(1)}M <span className="text-sm font-normal text-slate-400">Tokens</span></div>
                        <div className="text-xs text-slate-400 font-medium">Estimated Expenditure</div>
                      </div>
                      <div className="text-right">
                        <div className="text-emerald-500 font-bold flex items-center gap-1 justify-end">
                          <ShieldCheck size={14} /> {(forecasts[0].confidence_score * 100).toFixed(0)}% Confidence
                        </div>
                        <div className="text-xs text-slate-400">Growth Factor: {forecasts[0].growth_factor}x</div>
                      </div>
                    </div>
                    <div className="h-48 flex items-end gap-3 px-4">
                      {forecasts.slice(0, 5).map((f, i) => (
                        <div key={f.id} className="flex-1 flex flex-col items-center gap-4">
                          <div className="w-full bg-slate-100 rounded-2xl overflow-hidden relative group h-full flex items-end">
                            <div className={`w-full ${i === forecasts.length - 1 ? 'bg-indigo-600' : 'bg-slate-200'} rounded-t-xl transition-all duration-1000`} style={{ height: `${Math.min(100, (f.estimated_tokens / (forecasts[0].estimated_tokens * 1.2)) * 100)}%` }}></div>
                          </div>
                          <span className="text-[10px] font-bold text-slate-400">Period {i + 1}</span>
                        </div>
                      ))}
                    </div>
                  </>
                )}
             </div>
             <div className="space-y-6">
                <div className="bg-white border border-slate-200 p-6 rounded-3xl shadow-sm">
                  <div className="text-[10px] font-black text-slate-400 uppercase mb-2">Forecasts</div>
                  <div className="text-2xl font-bold text-indigo-600">{forecasts.length}</div>
                  <div className="text-[10px] text-slate-500 font-bold mt-1">Generated projections</div>
                </div>
                <div className="bg-white border border-slate-200 p-6 rounded-3xl shadow-sm">
                  <div className="text-[10px] font-black text-slate-400 uppercase mb-2">Insights</div>
                  <div className="text-2xl font-bold text-indigo-600">{insights.length}</div>
                  <div className="text-[10px] text-slate-500 font-bold mt-1">Strategic recommendations</div>
                </div>
             </div>
           </div>
        </section>

        {/* AI Insights Section */}
        <section>
          <h3 className="text-xs font-black text-slate-400 uppercase tracking-widest mb-6 flex items-center gap-2">
            <Lightbulb size={14} /> AI Strategic Insights
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8">
            {(insights || []).length === 0 ? (
              <div className="col-span-full py-20 bg-white border border-slate-200 rounded-[2rem] text-center">
                <Sparkles size={48} className="mx-auto mb-4 text-slate-200" />
                <p className="text-slate-400 font-bold text-sm mb-2">No Insights Generated Yet</p>
                <p className="text-slate-400 text-xs">Insights will appear as the system analyzes operational patterns.</p>
              </div>
            ) : (
              (insights || []).map(insight => (
                <InsightCard key={insight.id} insight={insight} />
              ))
            )}
          </div>
        </section>
      </div>
    </div>
  );
};

const InsightCard = ({ insight }: { insight: BusinessInsight }) => {
  const colors = {
    efficiency: 'bg-emerald-50 text-emerald-600 border-emerald-100',
    cost: 'bg-amber-50 text-amber-600 border-amber-100',
    growth: 'bg-indigo-50 text-indigo-600 border-indigo-100',
    risk: 'bg-rose-50 text-rose-600 border-rose-100'
  };

  return (
    <div className="bg-white border border-slate-200 p-8 rounded-[2rem] flex flex-col h-full hover:shadow-xl hover:shadow-slate-200/50 transition-all group">
      <div className={`w-fit p-3 rounded-2xl mb-6 border ${colors[insight.type]}`}>
        {insight.type === 'efficiency' ? <Target size={24} /> : 
         insight.type === 'cost' ? <TrendingDown size={24} /> :
         insight.type === 'growth' ? <TrendingUp size={24} /> :
         <AlertCircle size={24} />}
      </div>
      <div className="flex-1">
        <h3 className="text-lg font-bold mb-3 group-hover:text-indigo-600 transition-colors">{insight.title}</h3>
        <p className="text-slate-500 text-sm leading-relaxed mb-6">{insight.content}</p>
      </div>
      {insight.recommended_action && (
        <div className="pt-6 border-t border-slate-100">
          <div className="text-[10px] font-black text-slate-400 uppercase mb-3">Recommended Action</div>
          <button className="w-full flex items-center justify-between text-xs font-bold text-slate-900 group-hover:text-indigo-600">
            {insight.recommended_action}
            <ChevronRight size={14} />
          </button>
        </div>
      )}
    </div>
  );
};

export default BIPanelView;
