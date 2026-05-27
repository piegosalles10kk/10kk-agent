import React, { useState, useEffect, useCallback } from 'react';
import {
  Shield, AlertCircle, CheckCircle, Activity, FileText, Settings,
  ChevronRight, User, Building2, Users, MessageSquare, Paperclip,
  Send, AlertTriangle, Info, Zap, ArrowLeft, RefreshCw,
} from 'lucide-react';
import { itilApi, Incident, IncidentComment, IncidentEvidence, ChangeRequest, ITILDashboard } from '../services/itil';
import { organizationApi, Department, Team, Agent } from '../services/organization';

// ─── helpers ──────────────────────────────────────────────────────────────────

const PRIORITY_META: Record<string, { label: string; color: string; bg: string }> = {
  p0: { label: 'P0 — Crítico',  color: 'text-red-400',    bg: 'bg-red-500/20 border-red-500/40' },
  p1: { label: 'P1 — Alto',     color: 'text-orange-400', bg: 'bg-orange-500/20 border-orange-500/40' },
  p2: { label: 'P2 — Médio',    color: 'text-yellow-400', bg: 'bg-yellow-500/20 border-yellow-500/40' },
  p3: { label: 'P3 — Baixo',    color: 'text-blue-400',   bg: 'bg-blue-500/20 border-blue-500/40' },
};

const SEVERITY_META: Record<string, { label: string; color: string }> = {
  critical: { label: 'Critical', color: 'text-red-400' },
  high:     { label: 'High',     color: 'text-orange-400' },
  medium:   { label: 'Medium',   color: 'text-yellow-400' },
  low:      { label: 'Low',      color: 'text-blue-400' },
};

const STATUS_META: Record<string, { label: string; color: string; bg: string }> = {
  open:        { label: 'Aberto',       color: 'text-red-400',    bg: 'bg-red-500/15 border border-red-500/40' },
  in_progress: { label: 'Em Progresso', color: 'text-yellow-400', bg: 'bg-yellow-500/15 border border-yellow-500/40' },
  resolved:    { label: 'Resolvido',    color: 'text-emerald-400',bg: 'bg-emerald-500/15 border border-emerald-500/40' },
  closed:      { label: 'Fechado',      color: 'text-slate-400',  bg: 'bg-slate-500/15 border border-slate-500/40' },
};

const SOURCE_ICON: Record<string, React.ReactNode> = {
  qa:     <Zap size={12} />,
  manual: <User size={12} />,
  system: <Settings size={12} />,
};

function fmt(dt: string) {
  return new Date(dt).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' });
}

// ─── sub-components ───────────────────────────────────────────────────────────

const StatusBadge = ({ status }: { status: string }) => {
  const m = STATUS_META[status] ?? STATUS_META.open;
  return <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold ${m.bg} ${m.color}`}>{m.label}</span>;
};

const PriorityBadge = ({ priority }: { priority: string }) => {
  const m = PRIORITY_META[priority] ?? PRIORITY_META.p2;
  return <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold border ${m.bg} ${m.color}`}>{m.label}</span>;
};

const AuthorAvatar = ({ type, name }: { type: string; name: string }) => {
  const colors: Record<string, string> = {
    human:  'bg-blue-500/30 text-blue-300',
    agent:  'bg-purple-500/30 text-purple-300',
    system: 'bg-slate-500/30 text-slate-300',
  };
  return (
    <div className={`w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold flex-shrink-0 ${colors[type] ?? colors.system}`}>
      {name.slice(0, 2).toUpperCase()}
    </div>
  );
};

const EvidenceTypeIcon = ({ type }: { type: string }) => {
  const icons: Record<string, React.ReactNode> = {
    log:          <FileText size={14} />,
    text:         <MessageSquare size={14} />,
    api_response: <Activity size={14} />,
    screenshot:   <Paperclip size={14} />,
  };
  return <span className="text-slate-400">{icons[type] ?? icons.log}</span>;
};

// ─── Incident Detail Panel ─────────────────────────────────────────────────────

interface DetailProps {
  incident: Incident;
  departments: Department[];
  teams: Team[];
  agents: Agent[];
  onClose: () => void;
  onRefresh: () => void;
}

const IncidentDetail: React.FC<DetailProps> = ({ incident, departments, teams, agents, onClose, onRefresh }) => {
  const [inc, setInc] = useState<Incident>(incident);
  const [commentText, setCommentText] = useState('');
  const [authorName, setAuthorName] = useState('Humano');
  const [evidenceTitle, setEvidenceTitle] = useState('');
  const [evidenceContent, setEvidenceContent] = useState('');
  const [evidenceType, setEvidenceType] = useState('log');
  const [showEvidenceForm, setShowEvidenceForm] = useState(false);
  const [assignDept, setAssignDept] = useState(inc.assigned_department_id ?? '');
  const [assignTeam, setAssignTeam] = useState(inc.assigned_team_id ?? '');
  const [assignAgent, setAssignAgent] = useState(inc.assigned_agent_id ?? '');
  const [saving, setSaving] = useState(false);
  const [resolving, setResolving] = useState(false);

  const reload = useCallback(async () => {
    const fresh = await itilApi.getIncident(inc.id);
    setInc(fresh);
  }, [inc.id]);

  const submitComment = async () => {
    if (!commentText.trim()) return;
    setSaving(true);
    try {
      await itilApi.addComment(inc.id, { content: commentText.trim(), author_name: authorName, author_type: 'human' });
      setCommentText('');
      await reload();
    } finally {
      setSaving(false);
    }
  };

  const submitEvidence = async () => {
    if (!evidenceContent.trim()) return;
    setSaving(true);
    try {
      await itilApi.addEvidence(inc.id, {
        title: evidenceTitle || 'Evidência',
        content: evidenceContent.trim(),
        evidence_type: evidenceType,
        submitted_by: authorName,
      });
      setEvidenceTitle('');
      setEvidenceContent('');
      setShowEvidenceForm(false);
      await reload();
    } finally {
      setSaving(false);
    }
  };

  const submitAssign = async () => {
    setSaving(true);
    try {
      await itilApi.assignIncident(inc.id, {
        assigned_department_id: assignDept || undefined,
        assigned_team_id: assignTeam || undefined,
        assigned_agent_id: assignAgent || undefined,
      });
      await reload();
      onRefresh();
    } finally {
      setSaving(false);
    }
  };

  const doResolve = async () => {
    if (!confirm('Encerrar este chamado?')) return;
    setResolving(true);
    try {
      await itilApi.resolveIncident(inc.id);
      await reload();
      onRefresh();
    } finally {
      setResolving(false);
    }
  };

  const filteredTeams = assignDept ? teams.filter(t => t.department_id === assignDept) : teams;
  const filteredAgents = assignTeam ? agents.filter(a => a.team_id === assignTeam) : agents;

  // Merge comments + evidence into chronological timeline
  type TimelineItem =
    | { kind: 'comment'; data: IncidentComment }
    | { kind: 'evidence'; data: IncidentEvidence };

  const timeline: TimelineItem[] = [
    ...(inc.comments ?? []).map(c => ({ kind: 'comment' as const, data: c })),
    ...(inc.evidence ?? []).map(e => ({ kind: 'evidence' as const, data: e })),
  ].sort((a, b) => new Date(a.data.created_at).getTime() - new Date(b.data.created_at).getTime());

  const pm = PRIORITY_META[inc.priority] ?? PRIORITY_META.p2;
  const isResolved = inc.status === 'resolved' || inc.status === 'closed';

  return (
    <div className="flex flex-col h-full bg-slate-950 overflow-hidden">
      {/* Header */}
      <div className={`px-6 py-4 border-b border-white/5 flex items-start gap-4 ${pm.bg} border-l-4 ${pm.color.replace('text-', 'border-')}`}>
        <button onClick={onClose} className="mt-1 text-slate-400 hover:text-slate-100 transition-colors flex-shrink-0">
          <ArrowLeft size={20} />
        </button>
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1 flex-wrap">
            <StatusBadge status={inc.status} />
            <PriorityBadge priority={inc.priority} />
            <span className={`text-xs font-semibold ${SEVERITY_META[inc.severity]?.color ?? 'text-slate-400'}`}>
              {SEVERITY_META[inc.severity]?.label ?? inc.severity}
            </span>
            <span className="flex items-center gap-1 text-xs text-slate-500">
              {SOURCE_ICON[inc.source] ?? SOURCE_ICON.manual}
              {inc.source}
            </span>
          </div>
          <h2 className="text-lg font-bold text-slate-100 leading-snug">{inc.title}</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            #{inc.id.slice(0, 8)} · Criado {fmt(inc.created_at)}
            {inc.requester_name && <> · por <span className="text-slate-300">{inc.requester_name}</span></>}
            {inc.resolved_at && <> · Resolvido {fmt(inc.resolved_at)}</>}
          </p>
        </div>
        <div className="flex items-center gap-2 flex-shrink-0">
          <button onClick={reload} className="p-1.5 text-slate-400 hover:text-slate-100 transition-colors">
            <RefreshCw size={15} />
          </button>
          {!isResolved && (
            <button
              onClick={doResolve}
              disabled={resolving}
              className="px-4 py-1.5 bg-emerald-500 text-slate-950 text-sm font-bold rounded-lg hover:bg-emerald-400 transition-colors disabled:opacity-50"
            >
              {resolving ? 'Encerrando…' : 'Encerrar Chamado'}
            </button>
          )}
        </div>
      </div>

      <div className="flex-1 overflow-y-auto grid grid-cols-3 divide-x divide-white/5">
        {/* Timeline column */}
        <div className="col-span-2 flex flex-col p-5 gap-5 overflow-y-auto">
          {/* Description */}
          {inc.description && (
            <div className="bg-slate-900/60 rounded-xl p-4 border border-white/5">
              <p className="text-xs font-semibold text-slate-500 uppercase mb-2">Descrição</p>
              <p className="text-sm text-slate-300 whitespace-pre-wrap">{inc.description}</p>
            </div>
          )}

          {/* Timeline */}
          <div>
            <p className="text-xs font-semibold text-slate-500 uppercase mb-3">Linha do Tempo</p>
            <div className="relative space-y-0">
              {timeline.length === 0 && (
                <p className="text-sm text-slate-600 text-center py-6">Nenhuma atividade ainda.</p>
              )}
              {timeline.map((item, idx) => (
                <div key={item.data.id} className="flex gap-3 group">
                  {/* Connector */}
                  <div className="flex flex-col items-center">
                    {item.kind === 'comment' ? (
                      <AuthorAvatar type={(item.data as IncidentComment).author_type} name={(item.data as IncidentComment).author_name} />
                    ) : (
                      <div className="w-8 h-8 rounded-full bg-slate-800 border border-slate-700 flex items-center justify-center text-slate-400 flex-shrink-0">
                        <EvidenceTypeIcon type={(item.data as IncidentEvidence).evidence_type} />
                      </div>
                    )}
                    {idx < timeline.length - 1 && <div className="w-px flex-1 bg-white/5 mt-1 mb-1" />}
                  </div>

                  {/* Content */}
                  <div className="flex-1 pb-4">
                    {item.kind === 'comment' ? (
                      (() => {
                        const c = item.data as IncidentComment;
                        const isSystem = c.author_type === 'system';
                        return (
                          <div className={`rounded-xl p-3 text-sm ${isSystem ? 'bg-slate-800/40 border border-white/5 text-slate-400 italic text-xs' : 'bg-slate-900 border border-white/5 text-slate-200'}`}>
                            <div className="flex items-center gap-2 mb-1">
                              <span className={`font-semibold text-xs ${isSystem ? 'text-slate-500' : 'text-slate-300'}`}>{c.author_name}</span>
                              <span className="text-slate-600 text-xs">{fmt(c.created_at)}</span>
                              {!isSystem && <span className="text-xs text-slate-600 capitalize">({c.author_type})</span>}
                            </div>
                            <p className="whitespace-pre-wrap leading-relaxed">{c.content}</p>
                          </div>
                        );
                      })()
                    ) : (
                      (() => {
                        const e = item.data as IncidentEvidence;
                        return (
                          <details className="bg-slate-900 border border-white/5 rounded-xl overflow-hidden">
                            <summary className="flex items-center gap-2 px-3 py-2 cursor-pointer text-sm text-slate-300 hover:bg-slate-800/50">
                              <EvidenceTypeIcon type={e.evidence_type} />
                              <span className="font-semibold">{e.title || 'Evidência'}</span>
                              <span className="text-xs text-slate-500 ml-auto">{e.submitted_by} · {fmt(e.created_at)}</span>
                            </summary>
                            <div className="px-3 pb-3">
                              <pre className="text-xs text-slate-400 bg-slate-950 rounded-lg p-3 overflow-x-auto max-h-64 overflow-y-auto whitespace-pre-wrap">{e.content}</pre>
                            </div>
                          </details>
                        );
                      })()
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Add comment */}
          {!isResolved && (
            <div className="bg-slate-900/60 rounded-xl p-4 border border-white/5">
              <p className="text-xs font-semibold text-slate-500 uppercase mb-3">Adicionar Comentário</p>
              <div className="flex gap-2 mb-2">
                <input
                  value={authorName}
                  onChange={e => setAuthorName(e.target.value)}
                  placeholder="Seu nome"
                  className="text-xs bg-slate-800 border border-white/10 rounded-lg px-3 py-1.5 text-slate-300 w-40 focus:outline-none focus:border-emerald-500/50"
                />
              </div>
              <textarea
                value={commentText}
                onChange={e => setCommentText(e.target.value)}
                placeholder="Descreva a ação tomada, situação atual ou informações relevantes…"
                rows={3}
                className="w-full bg-slate-800 border border-white/10 rounded-xl px-4 py-3 text-sm text-slate-200 placeholder-slate-600 resize-none focus:outline-none focus:border-emerald-500/50"
              />
              <div className="flex justify-end mt-2">
                <button
                  onClick={submitComment}
                  disabled={saving || !commentText.trim()}
                  className="flex items-center gap-2 px-4 py-1.5 bg-emerald-500/90 text-slate-950 text-sm font-bold rounded-lg hover:bg-emerald-400 transition-colors disabled:opacity-40"
                >
                  <Send size={13} /> Comentar
                </button>
              </div>
            </div>
          )}

          {/* Evidence form */}
          {!isResolved && (
            <div className="bg-slate-900/60 rounded-xl p-4 border border-white/5">
              <div className="flex items-center justify-between mb-3">
                <p className="text-xs font-semibold text-slate-500 uppercase">Adicionar Evidência</p>
                <button
                  onClick={() => setShowEvidenceForm(v => !v)}
                  className="text-xs text-emerald-400 hover:text-emerald-300 transition-colors"
                >
                  {showEvidenceForm ? 'Cancelar' : '+ Nova'}
                </button>
              </div>
              {showEvidenceForm && (
                <div className="space-y-2">
                  <div className="flex gap-2">
                    <input
                      value={evidenceTitle}
                      onChange={e => setEvidenceTitle(e.target.value)}
                      placeholder="Título da evidência"
                      className="flex-1 text-sm bg-slate-800 border border-white/10 rounded-lg px-3 py-2 text-slate-300 focus:outline-none focus:border-emerald-500/50"
                    />
                    <select
                      value={evidenceType}
                      onChange={e => setEvidenceType(e.target.value)}
                      className="text-sm bg-slate-800 border border-white/10 rounded-lg px-3 py-2 text-slate-300 focus:outline-none focus:border-emerald-500/50"
                    >
                      <option value="log">Log</option>
                      <option value="text">Texto</option>
                      <option value="api_response">API Response</option>
                      <option value="screenshot">Screenshot</option>
                    </select>
                  </div>
                  <textarea
                    value={evidenceContent}
                    onChange={e => setEvidenceContent(e.target.value)}
                    placeholder="Cole o log, output ou descrição da evidência…"
                    rows={4}
                    className="w-full bg-slate-800 border border-white/10 rounded-xl px-4 py-3 text-sm text-slate-200 placeholder-slate-600 resize-none font-mono focus:outline-none focus:border-emerald-500/50"
                  />
                  <div className="flex justify-end">
                    <button
                      onClick={submitEvidence}
                      disabled={saving || !evidenceContent.trim()}
                      className="flex items-center gap-2 px-4 py-1.5 bg-blue-500/90 text-white text-sm font-bold rounded-lg hover:bg-blue-400 transition-colors disabled:opacity-40"
                    >
                      <Paperclip size={13} /> Anexar
                    </button>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Sidebar: assignment + info */}
        <div className="p-5 space-y-5 overflow-y-auto">
          {/* Assignment */}
          <div className="bg-slate-900/60 rounded-xl p-4 border border-white/5">
            <p className="text-xs font-semibold text-slate-500 uppercase mb-3 flex items-center gap-1.5">
              <Users size={12} /> Atribuição
            </p>
            <div className="space-y-2">
              <div>
                <label className="text-xs text-slate-500 mb-1 block">Departamento</label>
                <select
                  value={assignDept}
                  onChange={e => { setAssignDept(e.target.value); setAssignTeam(''); setAssignAgent(''); }}
                  className="w-full text-sm bg-slate-800 border border-white/10 rounded-lg px-3 py-2 text-slate-300 focus:outline-none focus:border-emerald-500/50"
                >
                  <option value="">— Nenhum —</option>
                  {departments.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}
                </select>
              </div>
              <div>
                <label className="text-xs text-slate-500 mb-1 block">Time</label>
                <select
                  value={assignTeam}
                  onChange={e => { setAssignTeam(e.target.value); setAssignAgent(''); }}
                  className="w-full text-sm bg-slate-800 border border-white/10 rounded-lg px-3 py-2 text-slate-300 focus:outline-none focus:border-emerald-500/50"
                >
                  <option value="">— Nenhum —</option>
                  {filteredTeams.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}
                </select>
              </div>
              <div>
                <label className="text-xs text-slate-500 mb-1 block">Agente</label>
                <select
                  value={assignAgent}
                  onChange={e => setAssignAgent(e.target.value)}
                  className="w-full text-sm bg-slate-800 border border-white/10 rounded-lg px-3 py-2 text-slate-300 focus:outline-none focus:border-emerald-500/50"
                >
                  <option value="">— Nenhum —</option>
                  {filteredAgents.map(a => <option key={a.id} value={a.id}>{a.name}</option>)}
                </select>
              </div>
              <button
                onClick={submitAssign}
                disabled={saving}
                className="w-full py-2 bg-slate-700 hover:bg-slate-600 text-slate-200 text-sm font-semibold rounded-lg transition-colors disabled:opacity-40"
              >
                Atribuir
              </button>
            </div>

            {/* Current assignment */}
            {(inc.assigned_department_id || inc.assigned_team_id || inc.assigned_agent_id) && (
              <div className="mt-3 pt-3 border-t border-white/5 space-y-1">
                {inc.assigned_department_id && (
                  <p className="text-xs text-slate-400 flex items-center gap-1.5">
                    <Building2 size={11} /> {departments.find(d => d.id === inc.assigned_department_id)?.name ?? inc.assigned_department_id}
                  </p>
                )}
                {inc.assigned_team_id && (
                  <p className="text-xs text-slate-400 flex items-center gap-1.5">
                    <Users size={11} /> {teams.find(t => t.id === inc.assigned_team_id)?.name ?? inc.assigned_team_id}
                  </p>
                )}
                {inc.assigned_agent_id && (
                  <p className="text-xs text-slate-400 flex items-center gap-1.5">
                    <User size={11} /> {agents.find(a => a.id === inc.assigned_agent_id)?.name ?? inc.assigned_agent_id}
                  </p>
                )}
              </div>
            )}
          </div>

          {/* Meta info */}
          <div className="bg-slate-900/60 rounded-xl p-4 border border-white/5 space-y-2">
            <p className="text-xs font-semibold text-slate-500 uppercase mb-2 flex items-center gap-1.5">
              <Info size={12} /> Informações
            </p>
            <MetaRow label="ID" value={`#${inc.id.slice(0, 8)}`} />
            <MetaRow label="Fonte" value={inc.source} />
            {inc.requester_name && <MetaRow label="Requerente" value={inc.requester_name} />}
            {inc.workflow_run_id && <MetaRow label="Run ID" value={inc.workflow_run_id.slice(0, 8)} />}
            <MetaRow label="Criado" value={fmt(inc.created_at)} />
            {inc.resolved_at && <MetaRow label="Resolvido" value={fmt(inc.resolved_at)} />}
            <MetaRow label="Comentários" value={String(inc.comments.length)} />
            <MetaRow label="Evidências" value={String(inc.evidence.length)} />
          </div>
        </div>
      </div>
    </div>
  );
};

const MetaRow = ({ label, value }: { label: string; value: string }) => (
  <div className="flex justify-between text-xs">
    <span className="text-slate-500">{label}</span>
    <span className="text-slate-300 font-medium truncate ml-2 max-w-[140px] text-right">{value}</span>
  </div>
);

// ─── Incident List Row ─────────────────────────────────────────────────────────

const IncidentRow = ({ inc, onClick }: { inc: Incident; onClick: () => void }) => {
  const pm = PRIORITY_META[inc.priority] ?? PRIORITY_META.p2;
  return (
    <button
      onClick={onClick}
      className="w-full text-left flex items-center gap-3 px-4 py-3 bg-slate-900/50 hover:bg-slate-800/60 border border-white/5 hover:border-white/10 rounded-xl transition-all group"
    >
      <div className={`w-2 h-2 rounded-full flex-shrink-0 ${pm.color.replace('text-', 'bg-')}`} />
      <div className="flex-1 min-w-0">
        <p className="text-sm font-semibold text-slate-200 truncate">{inc.title}</p>
        <p className="text-xs text-slate-500 mt-0.5">
          {fmt(inc.created_at)}
          {inc.requester_name && <> · {inc.requester_name}</>}
          {inc.comments.length > 0 && <> · {inc.comments.length} comentário{inc.comments.length > 1 ? 's' : ''}</>}
        </p>
      </div>
      <div className="flex items-center gap-2 flex-shrink-0">
        <StatusBadge status={inc.status} />
        <ChevronRight size={16} className="text-slate-600 group-hover:text-slate-400 transition-colors" />
      </div>
    </button>
  );
};

// ─── Main Component ────────────────────────────────────────────────────────────

const ITILView: React.FC = () => {
  const [dashboard, setDashboard] = useState<ITILDashboard | null>(null);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [changes, setChanges] = useState<ChangeRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'overview' | 'incidents' | 'changes'>('overview');
  const [selectedIncident, setSelectedIncident] = useState<Incident | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>('');
  const [departments, setDepartments] = useState<Department[]>([]);
  const [teams, setTeams] = useState<Team[]>([]);
  const [agents, setAgents] = useState<Agent[]>([]);

  const fetchData = useCallback(async () => {
    try {
      const [db, incs, crs] = await Promise.all([
        itilApi.getDashboard(),
        itilApi.getIncidents(),
        itilApi.getChangeRequests(),
      ]);
      setDashboard(db);
      setIncidents(incs);
      setChanges(crs);
    } catch (e) {
      console.error('ITIL fetch error', e);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchData();
    // Load org data for assignment dropdowns
    Promise.all([
      organizationApi.departments(),
      organizationApi.teams(),
      organizationApi.agents(),
    ]).then(([d, t, a]) => { setDepartments(d); setTeams(t); setAgents(a); }).catch(() => {});
  }, [fetchData]);

  const openIncident = (inc: Incident) => {
    // Navigate immediately with what we have, then refresh with full data
    setSelectedIncident({ ...inc, comments: inc.comments ?? [], evidence: inc.evidence ?? [] });
    itilApi.getIncident(inc.id)
      .then(fresh => setSelectedIncident(fresh))
      .catch(() => {/* keep the stub already shown */});
  };

  const filteredIncidents = statusFilter
    ? incidents.filter(i => i.status === statusFilter)
    : incidents;

  const openCount = incidents.filter(i => i.status === 'open' || i.status === 'in_progress').length;

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full text-white/50">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-emerald-400" />
      </div>
    );
  }

  // Detail view occupies full area
  if (selectedIncident) {
    return (
      <div className="h-full flex flex-col">
        <IncidentDetail
          incident={selectedIncident}
          departments={departments}
          teams={teams}
          agents={agents}
          onClose={() => setSelectedIncident(null)}
          onRefresh={fetchData}
        />
      </div>
    );
  }

  return (
    <div className="p-6 h-full overflow-y-auto bg-slate-950 text-slate-100">
      <div className="max-w-5xl mx-auto">
        {/* Header */}
        <header className="mb-8 flex items-center gap-4">
          <div className="p-3 bg-emerald-500/20 rounded-2xl text-emerald-400 shadow-[0_0_20px_rgba(16,185,129,0.2)]">
            <Shield size={26} />
          </div>
          <div className="flex-1">
            <h1 className="text-3xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-emerald-400 to-cyan-500">
              ITIL — Service Management
            </h1>
            <p className="text-slate-400 text-sm">Gestão de incidentes, mudanças e governança operacional.</p>
          </div>
          <button onClick={fetchData} className="p-2 text-slate-400 hover:text-slate-100 transition-colors">
            <RefreshCw size={16} />
          </button>
        </header>

        {/* Tabs */}
        <div className="flex gap-2 mb-6">
          {[
            { key: 'overview', label: 'Overview' },
            { key: 'incidents', label: `Incidentes (${openCount})` },
            { key: 'changes', label: `Mudanças (${changes.length})` },
          ].map(tab => (
            <button
              key={tab.key}
              onClick={() => setActiveTab(tab.key as any)}
              className={`px-5 py-2 rounded-xl text-sm font-semibold transition-all ${
                activeTab === tab.key
                  ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/40'
                  : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/50'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {/* Overview */}
        {activeTab === 'overview' && (
          <div className="space-y-6">
            <div className="grid grid-cols-2 lg:grid-cols-3 gap-4">
              <StatCard icon={AlertCircle} label="Incidentes Abertos" value={dashboard?.incidents_open ?? 0} color="red" onClick={() => setActiveTab('incidents')} />
              <StatCard icon={Settings}    label="Mudanças Pendentes" value={dashboard?.changes_pending ?? 0} color="cyan" onClick={() => setActiveTab('changes')} />
              <StatCard icon={FileText}    label="Service Requests"   value={dashboard?.service_requests_open ?? 0} color="blue" />
              <StatCard icon={Activity}    label="Runbooks Ativos"    value={dashboard?.runbooks_active ?? 0} color="emerald" />
              <StatCard icon={AlertTriangle} label="Problemas Abertos" value={dashboard?.problems_open ?? 0} color="orange" />
              <StatCard icon={CheckCircle}  label="SLAs Ativos"       value={dashboard?.sla_policies_active ?? 0} color="emerald" />
            </div>

            {/* Recent open incidents preview */}
            {incidents.filter(i => i.status === 'open' || i.status === 'in_progress').length > 0 && (
              <div>
                <p className="text-xs font-semibold text-slate-500 uppercase mb-3">Incidentes Recentes</p>
                <div className="space-y-2">
                  {incidents
                    .filter(i => i.status === 'open' || i.status === 'in_progress')
                    .slice(0, 5)
                    .map(inc => (
                      <IncidentRow key={inc.id} inc={inc} onClick={() => openIncident(inc)} />
                    ))}
                </div>
                {openCount > 5 && (
                  <button
                    onClick={() => setActiveTab('incidents')}
                    className="mt-2 text-xs text-emerald-400 hover:text-emerald-300 transition-colors"
                  >
                    Ver todos os {openCount} incidentes →
                  </button>
                )}
              </div>
            )}
          </div>
        )}

        {/* Incidents */}
        {activeTab === 'incidents' && (
          <div className="space-y-4">
            {/* Status filter */}
            <div className="flex items-center gap-2 flex-wrap">
              {['', 'open', 'in_progress', 'resolved', 'closed'].map(s => (
                <button
                  key={s}
                  onClick={() => setStatusFilter(s)}
                  className={`px-3 py-1 rounded-lg text-xs font-semibold transition-all ${
                    statusFilter === s
                      ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/40'
                      : 'text-slate-500 hover:text-slate-300 bg-slate-800/50'
                  }`}
                >
                  {s === '' ? 'Todos' : STATUS_META[s]?.label ?? s}
                </button>
              ))}
              <span className="text-xs text-slate-600 ml-auto">{filteredIncidents.length} chamado{filteredIncidents.length !== 1 ? 's' : ''}</span>
            </div>

            {filteredIncidents.length === 0 ? (
              <EmptyState icon={CheckCircle} message="Nenhum incidente encontrado." />
            ) : (
              <div className="space-y-2">
                {filteredIncidents.map(inc => (
                  <IncidentRow key={inc.id} inc={inc} onClick={() => openIncident(inc)} />
                ))}
              </div>
            )}
          </div>
        )}

        {/* Changes */}
        {activeTab === 'changes' && (
          <div className="space-y-3">
            {changes.length === 0 ? (
              <EmptyState icon={Settings} message="Nenhuma solicitação de mudança registrada." />
            ) : (
              changes.map(cr => <ChangeRequestCard key={cr.id} cr={cr} onRefresh={fetchData} />)
            )}
          </div>
        )}
      </div>
    </div>
  );
};

// ─── Change Request Card ──────────────────────────────────────────────────────

const CR_RISK_META: Record<string, string> = {
  low:      'text-blue-400',
  medium:   'text-yellow-400',
  high:     'text-orange-400',
  critical: 'text-red-400',
};

const ChangeRequestCard = ({ cr, onRefresh }: { cr: ChangeRequest; onRefresh: () => void }) => {
  const [busy, setBusy] = useState(false);

  const approve = async () => {
    setBusy(true);
    try { await itilApi.approveChangeRequest(cr.id); onRefresh(); } finally { setBusy(false); }
  };
  const implement = async () => {
    setBusy(true);
    try { await itilApi.implementChangeRequest(cr.id); onRefresh(); } finally { setBusy(false); }
  };

  return (
    <div className="bg-slate-900/50 border border-white/5 rounded-xl p-5 hover:border-white/10 transition-all">
      <div className="flex items-start justify-between gap-3 mb-3">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-blue-500/15 rounded-lg text-blue-400">
            <FileText size={16} />
          </div>
          <div>
            <h3 className="font-semibold text-slate-200">{cr.title}</h3>
            <p className="text-xs text-slate-500">
              Risco: <span className={`font-bold ${CR_RISK_META[cr.risk_level]}`}>{cr.risk_level.toUpperCase()}</span>
              {' · '}{fmt(cr.created_at)}
            </p>
          </div>
        </div>
        <span className="px-2.5 py-0.5 bg-slate-800 text-slate-300 text-xs font-semibold rounded-full capitalize flex-shrink-0">
          {cr.status.replace('_', ' ')}
        </span>
      </div>
      {cr.description && <p className="text-sm text-slate-400 mb-3">{cr.description}</p>}
      {cr.implementation_notes && (
        <div className="bg-slate-950/60 rounded-lg px-3 py-2 text-xs text-slate-400 italic mb-3 border border-white/5">
          {cr.implementation_notes}
        </div>
      )}
      <div className="flex gap-2">
        {cr.status === 'pending_approval' && (
          <button onClick={approve} disabled={busy} className="px-3 py-1.5 bg-emerald-500/20 text-emerald-400 border border-emerald-500/40 text-xs font-bold rounded-lg hover:bg-emerald-500/30 transition-colors disabled:opacity-40">
            Aprovar
          </button>
        )}
        {cr.status === 'approved' && (
          <button onClick={implement} disabled={busy} className="px-3 py-1.5 bg-blue-500/20 text-blue-400 border border-blue-500/40 text-xs font-bold rounded-lg hover:bg-blue-500/30 transition-colors disabled:opacity-40">
            Implementar
          </button>
        )}
      </div>
    </div>
  );
};

// ─── Misc ──────────────────────────────────────────────────────────────────────

const StatCard = ({ icon: Icon, label, value, color, onClick }: any) => (
  <button
    onClick={onClick}
    className={`bg-slate-900/50 border border-white/5 rounded-xl p-5 flex items-center gap-4 text-left transition-all ${onClick ? 'hover:border-white/10 hover:bg-slate-800/50 cursor-pointer' : 'cursor-default'}`}
  >
    <div className={`p-3 bg-${color}-500/10 rounded-xl text-${color}-400 flex-shrink-0`}>
      <Icon size={20} />
    </div>
    <div>
      <p className="text-xs text-slate-500 font-medium">{label}</p>
      <p className="text-2xl font-bold text-slate-100">{value}</p>
    </div>
  </button>
);

const EmptyState = ({ icon: Icon, message }: any) => (
  <div className="text-center py-16 bg-slate-900/30 rounded-xl border border-slate-800/50">
    <Icon className="mx-auto text-slate-700 mb-3" size={40} />
    <p className="text-slate-500">{message}</p>
  </div>
);

export default ITILView;
