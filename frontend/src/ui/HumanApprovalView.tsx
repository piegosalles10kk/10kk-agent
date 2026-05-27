import React, { useState, useEffect } from 'react';
import { 
  CheckCircle, 
  XCircle, 
  MessageSquare, 
  AlertTriangle, 
  Clock, 
  ShieldCheck,
  User,
  Send
} from 'lucide-react';
import { humanApprovalApi, HumanQuestion, ApprovalRequest } from '../services/humanApproval';

const HumanApprovalView: React.FC = () => {
  const [questions, setQuestions] = useState<HumanQuestion[]>([]);
  const [approvals, setApprovals] = useState<ApprovalRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'questions' | 'approvals'>('questions');
  const [answerTexts, setAnswerTexts] = useState<Record<string, string>>({});
  const [decisionReasons, setDecisionReasons] = useState<Record<string, string>>({});

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      const [qs, apps] = await Promise.all([
        humanApprovalApi.getQuestions(),
        humanApprovalApi.getApprovalRequests()
      ]);
      setQuestions(qs);
      setApprovals(apps);
    } catch (error) {
      console.error('Error fetching approval data:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleAnswer = async (id: string) => {
    const answer = answerTexts[id];
    if (!answer) return;
    try {
      await humanApprovalApi.answerQuestion(id, answer);
      fetchData();
    } catch (error) {
      console.error('Error answering question:', error);
    }
  };

  const handleDecision = async (id: string, action: 'approve' | 'reject') => {
    const reason = decisionReasons[id] || '';
    try {
      if (action === 'approve') {
        await humanApprovalApi.approveRequest(id, reason);
      } else {
        await humanApprovalApi.rejectRequest(id, reason);
      }
      fetchData();
    } catch (error) {
      console.error(`Error during ${action}:`, error);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full text-white/50">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-cyan-400"></div>
      </div>
    );
  }

  return (
    <div className="p-8 h-full overflow-y-auto bg-slate-950 text-slate-100">
      <div className="max-w-6xl mx-auto">
        <header className="mb-10">
          <h1 className="text-4xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-cyan-400 to-blue-600 mb-2">
            Human-in-the-Loop
          </h1>
          <p className="text-slate-400">Intervenções humanas em workflows automatizados e aprovações de segurança.</p>
        </header>

        <div className="flex gap-4 mb-8">
          <button 
            onClick={() => setActiveTab('questions')}
            className={`px-6 py-2 rounded-full transition-all flex items-center gap-2 ${
              activeTab === 'questions' 
              ? 'bg-cyan-500/20 text-cyan-400 border border-cyan-500/50 shadow-[0_0_15px_rgba(34,211,238,0.2)]' 
              : 'text-slate-400 hover:text-slate-200 bg-slate-900/50'
            }`}
          >
            <MessageSquare size={18} />
            Perguntas Pendentes
            {questions.filter(q => q.status === 'pending').length > 0 && (
              <span className="bg-cyan-500 text-slate-950 text-xs font-bold px-2 py-0.5 rounded-full ml-1">
                {questions.filter(q => q.status === 'pending').length}
              </span>
            )}
          </button>
          <button 
            onClick={() => setActiveTab('approvals')}
            className={`px-6 py-2 rounded-full transition-all flex items-center gap-2 ${
              activeTab === 'approvals' 
              ? 'bg-blue-500/20 text-blue-400 border border-blue-500/50 shadow-[0_0_15px_rgba(59,130,246,0.2)]' 
              : 'text-slate-400 hover:text-slate-200 bg-slate-900/50'
            }`}
          >
            <ShieldCheck size={18} />
            Aprovações Críticas
            {approvals.filter(a => a.status === 'pending').length > 0 && (
              <span className="bg-blue-500 text-slate-950 text-xs font-bold px-2 py-0.5 rounded-full ml-1">
                {approvals.filter(a => a.status === 'pending').length}
              </span>
            )}
          </button>
        </div>

        <div className="space-y-6">
          {activeTab === 'questions' ? (
            questions.length === 0 ? (
              <div className="text-center py-20 bg-slate-900/30 rounded-3xl border border-slate-800/50">
                <Clock className="mx-auto text-slate-700 mb-4" size={48} />
                <p className="text-slate-500 text-lg">Nenhuma pergunta pendente no momento.</p>
              </div>
            ) : (
              questions.map(q => (
                <div key={q.id} className="glass-morphism rounded-3xl p-6 border border-white/10 transition-all hover:border-cyan-500/30 bg-white/5 backdrop-blur-xl">
                  <div className="flex justify-between items-start mb-4">
                    <div className="flex items-center gap-3">
                      <div className="p-2 bg-cyan-500/20 rounded-xl text-cyan-400">
                        <User size={20} />
                      </div>
                      <div>
                        <h3 className="font-semibold text-lg text-slate-200">Agente solicita informação</h3>
                        <p className="text-xs text-slate-500">
                          Workflow: {q.workflow_run_id?.substring(0,8)}... | {new Date(q.asked_at).toLocaleString()}
                        </p>
                      </div>
                    </div>
                    <span className={`px-3 py-1 rounded-full text-xs font-medium ${
                      q.status === 'pending' ? 'bg-amber-500/20 text-amber-400' : 'bg-emerald-500/20 text-emerald-400'
                    }`}>
                      {q.status === 'pending' ? 'Pendente' : 'Respondida'}
                    </span>
                  </div>

                  <div className="mb-6 p-4 bg-slate-950/50 rounded-2xl border border-white/5 italic text-slate-300">
                    "{q.question}"
                  </div>

                  {q.context && (
                    <div className="mb-6">
                      <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-2">Contexto Adicional</p>
                      <div className="p-3 bg-slate-900/50 rounded-xl text-xs text-slate-400 font-mono overflow-x-auto">
                        {q.context}
                      </div>
                    </div>
                  )}

                  {q.status === 'pending' ? (
                    <div className="flex flex-col gap-3">
                      <textarea 
                        className="w-full bg-slate-900/50 border border-white/10 rounded-2xl p-4 text-slate-200 focus:outline-none focus:border-cyan-500/50 transition-colors resize-none"
                        placeholder="Digite sua resposta aqui..."
                        rows={3}
                        value={answerTexts[q.id] || ''}
                        onChange={(e) => setAnswerTexts({...answerTexts, [q.id]: e.target.value})}
                      />
                      <button 
                        onClick={() => handleAnswer(q.id)}
                        disabled={!answerTexts[q.id]}
                        className="self-end px-6 py-2 bg-cyan-500 hover:bg-cyan-600 disabled:opacity-50 disabled:hover:bg-cyan-500 text-slate-950 font-bold rounded-xl transition-all flex items-center gap-2"
                      >
                        <Send size={18} />
                        Enviar Resposta
                      </button>
                    </div>
                  ) : (
                    <div className="p-4 bg-emerald-500/5 rounded-2xl border border-emerald-500/20">
                      <p className="text-xs font-bold text-emerald-500 uppercase tracking-wider mb-2">Sua Resposta</p>
                      <p className="text-slate-300">{q.answer}</p>
                    </div>
                  )}
                </div>
              ))
            )
          ) : (
            approvals.length === 0 ? (
              <div className="text-center py-20 bg-slate-900/30 rounded-3xl border border-slate-800/50">
                <ShieldCheck className="mx-auto text-slate-700 mb-4" size={48} />
                <p className="text-slate-500 text-lg">Nenhum pedido de aprovação pendente.</p>
              </div>
            ) : (
              approvals.map(a => (
                <div key={a.id} className={`rounded-3xl p-6 border transition-all bg-white/5 backdrop-blur-xl ${
                  a.status === 'pending' ? 'border-white/10 hover:border-blue-500/30' : 
                  a.status === 'approved' ? 'border-emerald-500/20 bg-emerald-500/5' : 'border-rose-500/20 bg-rose-500/5'
                }`}>
                  <div className="flex justify-between items-start mb-4">
                    <div className="flex items-center gap-3">
                      <div className={`p-2 rounded-xl ${
                        a.risk_level === 'critical' ? 'bg-rose-500/20 text-rose-500 animate-pulse' :
                        a.risk_level === 'high' ? 'bg-orange-500/20 text-orange-400' :
                        'bg-blue-500/20 text-blue-400'
                      }`}>
                        <AlertTriangle size={20} />
                      </div>
                      <div>
                        <h3 className="font-semibold text-lg text-slate-200">{a.action_type}</h3>
                        <p className="text-xs text-slate-500">Solicitado por: {a.requested_by} | {new Date(a.created_at).toLocaleString()}</p>
                      </div>
                    </div>
                    <div className="flex flex-col items-end gap-2">
                      <span className={`px-3 py-1 rounded-full text-xs font-bold uppercase tracking-wider ${
                        a.risk_level === 'critical' ? 'bg-rose-500/20 text-rose-500' :
                        a.risk_level === 'high' ? 'bg-orange-500/20 text-orange-400' :
                        'bg-blue-500/20 text-blue-400'
                      }`}>
                        Risco: {a.risk_level}
                      </span>
                    </div>
                  </div>

                  <p className="mb-6 text-slate-300 bg-slate-950/30 p-4 rounded-2xl border border-white/5">
                    {a.description}
                  </p>

                  {a.status === 'pending' ? (
                    <div className="flex flex-col gap-4">
                      <input 
                        type="text"
                        className="bg-slate-900/50 border border-white/10 rounded-xl p-3 text-slate-200 focus:outline-none focus:border-blue-500/50 text-sm"
                        placeholder="Motivo da decisão (opcional)..."
                        value={decisionReasons[a.id] || ''}
                        onChange={(e) => setDecisionReasons({...decisionReasons, [a.id]: e.target.value})}
                      />
                      <div className="flex gap-3 self-end">
                        <button 
                          onClick={() => handleDecision(a.id, 'reject')}
                          className="px-6 py-2 bg-slate-800 hover:bg-rose-900/50 text-slate-300 hover:text-rose-400 font-bold rounded-xl border border-white/5 transition-all flex items-center gap-2"
                        >
                          <XCircle size={18} />
                          Rejeitar
                        </button>
                        <button 
                          onClick={() => handleDecision(a.id, 'approve')}
                          className="px-6 py-2 bg-blue-500 hover:bg-blue-600 text-slate-950 font-bold rounded-xl shadow-lg shadow-blue-500/20 transition-all flex items-center gap-2"
                        >
                          <CheckCircle size={18} />
                          Aprovar Ação
                        </button>
                      </div>
                    </div>
                  ) : (
                    <div className="flex items-center gap-2 text-sm font-medium">
                      {a.status === 'approved' ? (
                        <span className="text-emerald-500 flex items-center gap-1.5 bg-emerald-500/10 px-4 py-2 rounded-xl border border-emerald-500/20">
                          <CheckCircle size={16} /> APROVADO em {new Date(a.decided_at!).toLocaleDateString()}
                          {a.decision_reason && <span className="text-slate-400 ml-2 font-normal italic">"{a.decision_reason}"</span>}
                        </span>
                      ) : (
                        <span className="text-rose-500 flex items-center gap-1.5 bg-rose-500/10 px-4 py-2 rounded-xl border border-rose-500/20">
                          <XCircle size={16} /> REJEITADO em {new Date(a.decided_at!).toLocaleDateString()}
                          {a.decision_reason && <span className="text-slate-400 ml-2 font-normal italic">"{a.decision_reason}"</span>}
                        </span>
                      )}
                    </div>
                  )}
                </div>
              ))
            )
          )}
        </div>
      </div>

      <style>{`
        .glass-morphism {
          background: rgba(255, 255, 255, 0.03);
          backdrop-filter: blur(20px);
          -webkit-backdrop-filter: blur(20px);
          border: 1px solid rgba(255, 255, 255, 0.05);
        }
      `}</style>
    </div>
  );
};

export default HumanApprovalView;
