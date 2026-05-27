import React, { useState, useEffect } from 'react';
import { 
  Users, 
  UserPlus, 
  UserMinus, 
  TrendingUp, 
  Briefcase, 
  Star, 
  Search,
  Filter,
  CheckCircle,
  XCircle,
  Clock,
  ChevronRight,
  MoreVertical,
  DollarSign,
  Cpu
} from 'lucide-react';
import { hiringApi as defaultApi, AgentCandidate, HireRequest, FireRequest } from '../services/hiring';

interface HiringViewProps {
  api?: typeof defaultApi;
}

const HiringView: React.FC<HiringViewProps> = ({ api = defaultApi }) => {
  const [candidates, setCandidates] = useState<AgentCandidate[]>([]);
  const [hireRequests, setHireRequests] = useState<HireRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'candidates' | 'requests' | 'terminations'>('candidates');

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      const [cs, hrs] = await Promise.all([
        api.getCandidates(),
        api.getHireRequests()
      ]);
      setCandidates(cs);
      setHireRequests(hrs);
    } catch (error) {
      console.error('Error fetching hiring data:', error);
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
        <header className="mb-10 flex justify-between items-start">
          <div>
            <div className="flex items-center gap-3 mb-2">
              <div className="p-2 bg-indigo-600 rounded-xl text-white shadow-lg shadow-indigo-200">
                <Users size={24} />
              </div>
              <h1 className="text-3xl font-bold tracking-tight">Talent & Growth</h1>
            </div>
            <p className="text-slate-500">Gestão orgânica da força de trabalho artificial e expansão de departamentos.</p>
          </div>
          <div className="flex gap-4">
            <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-sm flex items-center gap-4">
              <div className="p-2 bg-emerald-100 text-emerald-600 rounded-lg">
                <TrendingUp size={20} />
              </div>
              <div>
                <div className="text-[10px] font-bold text-slate-400 uppercase">Growth Rate</div>
                <div className="text-lg font-bold">+12% / mo</div>
              </div>
            </div>
          </div>
        </header>

        {/* Tabs */}
        <div className="mb-8 flex gap-8 border-b border-slate-200">
          <TabButton active={activeTab === 'candidates'} onClick={() => setActiveTab('candidates')} label="Available Talent" count={candidates.length} />
          <TabButton active={activeTab === 'requests'} onClick={() => setActiveTab('requests')} label="Hire Requests" count={hireRequests.length} />
          <TabButton active={activeTab === 'terminations'} onClick={() => setActiveTab('terminations')} label="Performance & Exit" count={0} />
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          {/* Main Area */}
          <div className="lg:col-span-2 space-y-6">
            {activeTab === 'candidates' && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                {(candidates || []).length === 0 ? (
                  <div className="col-span-2 py-20 text-center bg-white border-2 border-dashed border-slate-200 rounded-3xl">
                    <Search size={48} className="mx-auto mb-4 text-slate-200" />
                    <p className="text-slate-400 font-medium">No candidates available right now.</p>
                  </div>
                ) : (
                  (candidates || []).map(candidate => (
                    <CandidateCard key={candidate.id} candidate={candidate} />
                  ))
                )}
              </div>
            )}

            {activeTab === 'requests' && (
              <div className="space-y-4">
                {(hireRequests || []).map(req => (
                  <RequestRow key={req.id} request={req} />
                ))}
              </div>
            )}

            {activeTab === 'terminations' && (
              <div className="bg-white border border-slate-200 rounded-3xl p-12 text-center">
                <UserMinus size={48} className="mx-auto mb-4 text-slate-200" />
                <h3 className="font-bold text-slate-400">All agents meeting performance thresholds.</h3>
                <p className="text-sm text-slate-400 mt-2">No terminations requested.</p>
              </div>
            )}
          </div>

          {/* Right Column: Insights */}
          <div className="space-y-6">
            <div className="bg-indigo-900 text-white p-6 rounded-3xl shadow-xl shadow-indigo-200">
              <h3 className="font-bold mb-4 flex items-center gap-2">
                <Cpu size={18} /> Organic Optimization
              </h3>
              <p className="text-indigo-100 text-sm mb-6 leading-relaxed">
                Nossa IA detectou uma alta demanda no departamento de **QA Browser**. Recomendamos a contratação de mais um Agente Tester.
              </p>
              <button className="w-full bg-white text-indigo-900 py-3 rounded-2xl font-bold text-sm hover:bg-indigo-50 transition-all">
                Auto-generate Profile
              </button>
            </div>

            <div className="bg-white border border-slate-200 p-6 rounded-3xl">
              <h3 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-4">Market Trends</h3>
              <div className="space-y-4">
                <TrendItem label="DevOps Agents" status="High Demand" color="text-rose-500" />
                <TrendItem label="RAG Specialists" status="Trending" color="text-indigo-500" />
                <TrendItem label="Legal AI" status="Stable" color="text-slate-500" />
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

const TabButton = ({ active, onClick, label, count }: any) => (
  <button 
    onClick={onClick}
    className={`pb-4 text-sm font-bold transition-all border-b-2 flex items-center gap-2 ${
      active ? 'border-indigo-600 text-indigo-600' : 'border-transparent text-slate-400 hover:text-slate-600'
    }`}
  >
    {label}
    <span className={`text-[10px] px-2 py-0.5 rounded-full ${active ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-400'}`}>
      {count}
    </span>
  </button>
);

const CandidateCard = ({ candidate }: { candidate: AgentCandidate }) => (
  <div className="bg-white border border-slate-200 p-6 rounded-3xl hover:shadow-xl hover:shadow-slate-200/50 transition-all group">
    <div className="flex justify-between items-start mb-6">
      <div className="p-3 bg-indigo-50 text-indigo-600 rounded-2xl group-hover:bg-indigo-600 group-hover:text-white transition-all">
        <Star size={24} />
      </div>
      <div className="flex gap-1">
        {[1,2,3,4,5].map(i => <Star key={i} size={12} className={i <= 4 ? 'fill-amber-400 text-amber-400' : 'text-slate-200'} />)}
      </div>
    </div>
    <div className="mb-6">
      <h3 className="font-bold text-lg mb-1">{candidate.name}</h3>
      <p className="text-sm text-slate-500">{candidate.role}</p>
    </div>
    <div className="flex justify-between items-center pt-6 border-t border-slate-100">
      <div className="flex items-center gap-1 text-slate-500 font-bold text-sm">
        <DollarSign size={14} />
        {candidate.estimated_cost_score} <span className="text-[10px] font-normal text-slate-400">score</span>
      </div>
      <button className="text-xs font-bold text-indigo-600 hover:underline flex items-center gap-1">
        Request Hire <ChevronRight size={14} />
      </button>
    </div>
  </div>
);

const RequestRow = ({ request }: { request: HireRequest }) => (
  <div className="bg-white border border-slate-200 p-5 rounded-3xl flex items-center justify-between">
    <div className="flex items-center gap-4">
      <div className={`p-3 rounded-2xl ${
        request.status === 'approved' ? 'bg-emerald-50 text-emerald-600' :
        request.status === 'pending' ? 'bg-indigo-50 text-indigo-600' :
        'bg-slate-50 text-slate-400'
      }`}>
        <UserPlus size={20} />
      </div>
      <div>
        <div className="font-bold text-sm">{request.justification}</div>
        <div className="text-[10px] text-slate-400 flex items-center gap-2 mt-1">
          <Clock size={10} /> {new Date(request.created_at).toLocaleDateString()}
        </div>
      </div>
    </div>
    <div className="flex items-center gap-4">
      <span className={`text-[10px] font-bold px-3 py-1 rounded-full uppercase ${
        request.status === 'approved' ? 'bg-emerald-100 text-emerald-600' :
        request.status === 'pending' ? 'bg-indigo-100 text-indigo-600' :
        'bg-slate-100 text-slate-400'
      }`}>
        {request.status}
      </span>
      <button className="p-2 text-slate-400 hover:text-slate-600">
        <MoreVertical size={16} />
      </button>
    </div>
  </div>
);

const TrendItem = ({ label, status, color }: any) => (
  <div className="flex justify-between items-center">
    <span className="text-sm font-medium text-slate-600">{label}</span>
    <span className={`text-[10px] font-bold ${color} uppercase`}>{status}</span>
  </div>
);

export default HiringView;
