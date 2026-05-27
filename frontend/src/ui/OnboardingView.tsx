import React, { useState, useEffect, useRef } from 'react';
import {
  Sparkles,
  CheckCircle2,
  GitFork,
  Users,
  Bot,
  Send,
  User,
  Settings,
  ArrowRight,
  ArrowLeft,
  Star,
  AlertCircle,
  Loader2,
} from 'lucide-react';
import { bootstrapApi as defaultApi, BootstrapStatus } from '../services/bootstrap';
import { LLMModel, setDefaultModel } from '../services/llmSettings';

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000';

interface OnboardingViewProps {
  api?: typeof defaultApi;
  onComplete?: () => void;
}

interface ChatMessage {
  role: 'assistant' | 'user';
  content: string;
}

type ProviderOption = {
  id: string;
  name: string;
  needsApiKey: boolean;
  needsBaseUrl: boolean;
  defaultBaseUrl?: string;
  placeholder?: string;
};

const PROVIDER_OPTIONS: ProviderOption[] = [
  { id: 'openai',      name: 'OpenAI (GPT-4)',       needsApiKey: true,  needsBaseUrl: false, placeholder: 'sk-...' },
  { id: 'anthropic',   name: 'Anthropic (Claude)',    needsApiKey: true,  needsBaseUrl: false, placeholder: 'sk-ant-...' },
  { id: 'gemini',      name: 'Google Gemini',         needsApiKey: true,  needsBaseUrl: false, placeholder: 'AIza...' },
  { id: 'deepseek',    name: 'DeepSeek',              needsApiKey: true,  needsBaseUrl: false, placeholder: 'sk-...' },
  { id: 'ollama',      name: 'Ollama (Local)',         needsApiKey: false, needsBaseUrl: true,  defaultBaseUrl: 'http://localhost:11434' },
  { id: 'custom_openai', name: 'Custom OpenAI',       needsApiKey: false, needsBaseUrl: true,  defaultBaseUrl: '' },
];

const OnboardingView: React.FC<OnboardingViewProps> = ({ api = defaultApi, onComplete }) => {
  const [step, setStep] = useState(0);       // 0: LLM, 1: Chat, 2: Blueprint
  const [subStep, setSubStep] = useState(0); // 0: provider, 1: key/url, 2: models
  const [status, setStatus] = useState<BootstrapStatus | null>(null);

  // LLM setup state
  const [selectedProvider, setSelectedProvider] = useState<ProviderOption>(PROVIDER_OPTIONS[0]);
  const [apiKey, setApiKey] = useState('');
  const [baseUrl, setBaseUrl] = useState('');
  const [validating, setValidating] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [discoveredModels, setDiscoveredModels] = useState<LLMModel[]>([]);
  const [selectedDefaultId, setSelectedDefaultId] = useState<string | null>(null);
  const [savingDefault, setSavingDefault] = useState(false);

  // Chat state
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputMessage, setInputMessage] = useState('');
  const [isTyping, setIsTyping] = useState(false);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const chatEndRef = useRef<HTMLDivElement>(null);

  // Blueprint state
  const [blueprint, setBlueprint] = useState<any>(null);
  const [confirmingBlueprint, setConfirmingBlueprint] = useState(false);

  async function createOnboardingSession() {
    if ('createSession' in api && typeof api.createSession === 'function') {
      return api.createSession();
    }
    return { id: 'local-session', status: 'active', user_context: {} };
  }

  useEffect(() => {
    api.getStatus().then(s => {
      setStatus(s);
      if (s.has_llm) {
        setStep(1);
        createOnboardingSession().then(session => setSessionId(session.id)).catch(() => undefined);
        setMessages([
          { role: 'assistant', content: 'Olá! Sou o seu Agente Orquestrador. Sua empresa ainda não possui agentes configurados.' },
          { role: 'assistant', content: 'Me conte sobre o seu negócio: o que sua empresa faz e quais áreas você quer automatizar?' },
        ]);
      }
    });
  }, [api]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isTyping]);

  // ── Sub-step 0: select provider ──────────────────────────────────────────
  function handleSelectProvider(opt: ProviderOption) {
    setSelectedProvider(opt);
    setApiKey('');
    setBaseUrl(opt.defaultBaseUrl ?? '');
    setValidationError(null);
  }

  function handleNextToCredentials() {
    setValidationError(null);
    setSubStep(1);
  }

  // ── Sub-step 1: validate key / url ────────────────────────────────────────
  async function handleValidate(e: React.FormEvent) {
    e.preventDefault();
    setValidationError(null);
    setValidating(true);
    try {
      const payload: Record<string, any> = {
        name: selectedProvider.name,
        provider_type: selectedProvider.id,
        is_enabled: true,
      };
      if (selectedProvider.needsApiKey && apiKey) payload.api_key = apiKey;
      if (selectedProvider.needsBaseUrl && baseUrl) payload.base_url = baseUrl;

      const res = await fetch(`${API_BASE}/api/settings/llm/providers`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });

      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        setValidationError(body.detail ?? `Falha na validação (${res.status})`);
        return;
      }

      const provider = await res.json();
      const models: LLMModel[] = provider.models ?? [];
      setDiscoveredModels(models);
      setSelectedDefaultId(models[0]?.id ?? null);
      setSubStep(2);
    } catch (err: any) {
      setValidationError(err.message ?? 'Erro de rede ao conectar ao provedor');
    } finally {
      setValidating(false);
    }
  }

  // ── Sub-step 2: pick default model → go to chat ───────────────────────────
  async function handleFinishLLMSetup() {
    setSavingDefault(true);
    try {
      if (selectedDefaultId) {
        await setDefaultModel(selectedDefaultId);
      }
    } finally {
      setSavingDefault(false);
    }
    setStatus(prev => prev ? { ...prev, has_llm: true } : null);
    const session = await createOnboardingSession();
    setSessionId(session.id);
    setStep(1);
    setMessages([
      { role: 'assistant', content: 'LLM configurada com sucesso! Sou o seu Agente Orquestrador.' },
      { role: 'assistant', content: 'Me conte sobre o seu negócio: o que sua empresa faz e quais áreas você quer automatizar?' },
    ]);
  }

  // ── Step 1: chat ─────────────────────────────────────────────────────────
  const handleSendMessage = async (e?: React.FormEvent) => {
    e?.preventDefault();
    if (!inputMessage.trim() || isTyping) return;
    const userText = inputMessage.trim();
    setMessages(prev => [...prev, { role: 'user', content: userText }]);
    setInputMessage('');
    setIsTyping(true);

    try {
      const activeSessionId = sessionId ?? (await createOnboardingSession()).id;
      if (!sessionId) setSessionId(activeSessionId);
      if (!('chatWithSession' in api) || typeof api.chatWithSession !== 'function') {
        const result = await api.generateBlueprint(userText);
        setBlueprint(result);
        setStep(2);
        return;
      }
      const response = await api.chatWithSession(activeSessionId, userText);
      setMessages(prev => [...prev, { role: 'assistant', content: response.message }]);
      if (response.blueprint_ready) {
        const result = 'generateSessionBlueprint' in api && typeof api.generateSessionBlueprint === 'function'
          ? await api.generateSessionBlueprint(activeSessionId, String(response.collected_data.company_name ?? userText))
          : await api.generateBlueprint(String(response.collected_data.company_name ?? userText));
        setBlueprint(result);
        setStep(2);
      }
    } catch (err: any) {
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: 'Tive dificuldade para interpretar a última resposta. Pode responder de novo em uma frase curta, com os departamentos prioritários e principais dores?',
      }]);
    } finally {
      setIsTyping(false);
    }
  };

  async function handleConfirmBlueprint() {
    if (!blueprint?.id || confirmingBlueprint) return;
    setConfirmingBlueprint(true);
    try {
      if ('approveBlueprint' in api && typeof api.approveBlueprint === 'function') await api.approveBlueprint(blueprint.id);
      if ('applyBlueprint' in api && typeof api.applyBlueprint === 'function') await api.applyBlueprint(blueprint.id);
      onComplete?.();
    } catch (err: any) {
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: err.message ?? 'Nao consegui criar a empresa a partir do blueprint.',
      }]);
      setStep(1);
    } finally {
      setConfirmingBlueprint(false);
    }
  }

  if (!status) return null;

  return (
    <div className="fixed inset-0 z-[100] bg-slate-950 flex items-center justify-center p-6 font-sans overflow-hidden">
      {/* Background glow */}
      <div className="absolute inset-0 overflow-hidden pointer-events-none opacity-20">
        <div className="absolute -top-[10%] -left-[10%] w-[40%] h-[40%] bg-indigo-500 rounded-full blur-[120px] animate-pulse" />
        <div className="absolute -bottom-[10%] -right-[10%] w-[40%] h-[40%] bg-blue-500 rounded-full blur-[120px] animate-pulse delay-700" />
      </div>

      <div className="w-full max-w-5xl h-[85vh] bg-slate-900 border border-slate-800 rounded-[3rem] shadow-2xl overflow-hidden relative flex flex-col md:flex-row">

        {/* Sidebar */}
        <div className="w-full md:w-72 bg-slate-950/80 p-10 flex flex-col justify-between border-r border-slate-800 shrink-0">
          <div>
            <div className="flex items-center gap-3 mb-8">
              <div className="p-2 bg-indigo-500/20 rounded-xl text-indigo-400 border border-indigo-500/30">
                <Bot size={24} />
              </div>
              <h2 className="text-xl font-black italic uppercase tracking-tighter text-white">Bootstrap Agent</h2>
            </div>
            <p className="text-slate-400 text-sm leading-relaxed">
              Guio a criação inicial da sua empresa, definindo departamentos e contratando seus primeiros agentes.
            </p>
          </div>
          <div className="space-y-5">
            <SidebarStep num={1} label="Conexão LLM" active={step === 0} done={step > 0}>
              {step === 0 && (
                <div className="pl-12 mt-2 space-y-1">
                  {['Provedor', 'Credenciais', 'Modelos'].map((label, i) => (
                    <div key={i} className={`text-[10px] font-bold uppercase tracking-widest flex items-center gap-2 ${subStep === i ? 'text-indigo-300' : subStep > i ? 'text-emerald-400' : 'text-slate-600'}`}>
                      {subStep > i ? <CheckCircle2 size={10} /> : <span className="w-2 h-2 rounded-full border border-current inline-block" />}
                      {label}
                    </div>
                  ))}
                </div>
              )}
            </SidebarStep>
            <SidebarStep num={2} label="Diálogo" active={step === 1} done={step > 1} />
            <SidebarStep num={3} label="Revisão" active={step === 2} done={step > 2} />
          </div>
        </div>

        {/* Main content */}
        <div className="flex-1 flex flex-col overflow-hidden bg-slate-900">

          {/* ── STEP 0: LLM SETUP ─────────────────────────────────────────── */}
          {step === 0 && (
            <div className="flex-1 overflow-y-auto flex flex-col p-10">

              {/* Sub-step 0: pick provider */}
              {subStep === 0 && (
                <div className="flex flex-col gap-6 animate-in fade-in slide-in-from-bottom-4 duration-500">
                  <div>
                    <p className="text-xs font-bold text-indigo-400 uppercase tracking-widest mb-1">Passo 1 de 3</p>
                    <h3 className="text-2xl font-black text-white tracking-tighter">Selecione o Provedor LLM</h3>
                    <p className="text-slate-400 text-sm mt-2">Escolha o provedor de inteligência artificial que alimentará os seus agentes.</p>
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    {PROVIDER_OPTIONS.map(opt => (
                      <button
                        key={opt.id}
                        type="button"
                        onClick={() => handleSelectProvider(opt)}
                        className={`flex items-center gap-3 p-4 rounded-2xl border transition-all text-left ${
                          selectedProvider.id === opt.id
                            ? 'border-indigo-500 bg-indigo-500/10'
                            : 'border-slate-800 bg-slate-950 hover:border-slate-700'
                        }`}
                      >
                        <div className={`w-2.5 h-2.5 rounded-full shrink-0 ${selectedProvider.id === opt.id ? 'bg-indigo-400' : 'bg-slate-600'}`} />
                        <span className={`text-sm font-bold ${selectedProvider.id === opt.id ? 'text-indigo-200' : 'text-slate-400'}`}>{opt.name}</span>
                      </button>
                    ))}
                  </div>
                  <div className="mt-auto flex justify-end">
                    <button
                      type="button"
                      onClick={handleNextToCredentials}
                      className="flex items-center gap-2 px-6 py-3 bg-indigo-600 hover:bg-indigo-500 text-white rounded-2xl font-black text-sm uppercase tracking-widest transition-all"
                    >
                      Próximo <ArrowRight size={16} />
                    </button>
                  </div>
                </div>
              )}

              {/* Sub-step 1: enter key / URL */}
              {subStep === 1 && (
                <div className="flex flex-col gap-6 animate-in fade-in slide-in-from-right-4 duration-500">
                  <div>
                    <p className="text-xs font-bold text-indigo-400 uppercase tracking-widest mb-1">Passo 2 de 3 — {selectedProvider.name}</p>
                    <h3 className="text-2xl font-black text-white tracking-tighter">
                      {selectedProvider.needsApiKey ? 'Insira sua API Key' : 'Configure o Endereço Local'}
                    </h3>
                    <p className="text-slate-400 text-sm mt-2">
                      {selectedProvider.needsApiKey
                        ? 'Sua chave será validada em tempo real contra a API do provedor.'
                        : 'Informe a URL do serviço local. A conexão será testada automaticamente.'}
                    </p>
                  </div>

                  <form onSubmit={handleValidate} className="flex flex-col gap-4">
                    {selectedProvider.needsApiKey && (
                      <div className="flex flex-col gap-1">
                        <label className="text-xs font-bold text-slate-400 uppercase tracking-widest">API Key</label>
                        <input
                          type="password"
                          value={apiKey}
                          onChange={e => setApiKey(e.target.value)}
                          required
                          placeholder={selectedProvider.placeholder ?? 'Insira sua API Key'}
                          className="bg-slate-950 border border-slate-700 rounded-xl px-4 py-3 text-sm text-white focus:outline-none focus:border-indigo-500 transition-colors"
                        />
                      </div>
                    )}
                    {selectedProvider.needsBaseUrl && (
                      <div className="flex flex-col gap-1">
                        <label className="text-xs font-bold text-slate-400 uppercase tracking-widest">URL do Serviço</label>
                        <input
                          type="url"
                          value={baseUrl}
                          onChange={e => setBaseUrl(e.target.value)}
                          required
                          placeholder={selectedProvider.defaultBaseUrl || 'http://localhost:11434'}
                          className="bg-slate-950 border border-slate-700 rounded-xl px-4 py-3 text-sm text-white focus:outline-none focus:border-indigo-500 transition-colors"
                        />
                      </div>
                    )}

                    {validationError && (
                      <div className="flex items-start gap-3 bg-red-950/50 border border-red-800 rounded-xl px-4 py-3">
                        <AlertCircle size={16} className="text-red-400 mt-0.5 shrink-0" />
                        <p className="text-red-300 text-sm">{validationError}</p>
                      </div>
                    )}

                    <div className="flex gap-3 mt-2">
                      <button
                        type="button"
                        onClick={() => { setSubStep(0); setValidationError(null); }}
                        className="flex items-center gap-2 px-4 py-3 border border-slate-700 text-slate-300 rounded-2xl font-bold text-sm hover:bg-slate-800 transition-all"
                      >
                        <ArrowLeft size={16} /> Voltar
                      </button>
                      <button
                        type="submit"
                        disabled={validating || (selectedProvider.needsApiKey && !apiKey) || (selectedProvider.needsBaseUrl && !baseUrl)}
                        className="flex-1 flex items-center justify-center gap-2 py-3 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white rounded-2xl font-black text-sm uppercase tracking-widest transition-all"
                      >
                        {validating ? <><Loader2 size={16} className="animate-spin" /> Validando...</> : <>Validar e Conectar <ArrowRight size={16} /></>}
                      </button>
                    </div>
                  </form>
                </div>
              )}

              {/* Sub-step 2: pick default model */}
              {subStep === 2 && (
                <div className="flex flex-col gap-6 animate-in fade-in slide-in-from-right-4 duration-500">
                  <div>
                    <p className="text-xs font-bold text-emerald-400 uppercase tracking-widest mb-1">Passo 3 de 3 — Provedor validado ✓</p>
                    <h3 className="text-2xl font-black text-white tracking-tighter">Modelos Disponíveis</h3>
                    <p className="text-slate-400 text-sm mt-2">
                      {discoveredModels.length} modelo{discoveredModels.length !== 1 ? 's' : ''} encontrado{discoveredModels.length !== 1 ? 's' : ''}.
                      Selecione o modelo padrão que seus agentes usarão.
                    </p>
                  </div>

                  <div className="flex flex-col gap-2 max-h-72 overflow-y-auto pr-1">
                    {discoveredModels.map(model => (
                      <button
                        key={model.id}
                        type="button"
                        onClick={() => setSelectedDefaultId(model.id)}
                        className={`flex items-center justify-between px-4 py-3 rounded-xl border transition-all text-left ${
                          selectedDefaultId === model.id
                            ? 'border-indigo-500 bg-indigo-500/10'
                            : 'border-slate-800 bg-slate-950 hover:border-slate-700'
                        }`}
                      >
                        <div>
                          <p className={`text-sm font-bold ${selectedDefaultId === model.id ? 'text-indigo-200' : 'text-slate-300'}`}>{model.display_name}</p>
                          <p className="text-xs text-slate-500 mt-0.5">{model.model_name}{model.context_window ? ` · ${(model.context_window / 1000).toFixed(0)}k ctx` : ''}</p>
                        </div>
                        {selectedDefaultId === model.id && <Star size={16} className="text-indigo-400 shrink-0" />}
                      </button>
                    ))}
                  </div>

                  <div className="flex gap-3 mt-auto">
                    <button
                      type="button"
                      onClick={() => setSubStep(1)}
                      className="flex items-center gap-2 px-4 py-3 border border-slate-700 text-slate-300 rounded-2xl font-bold text-sm hover:bg-slate-800 transition-all"
                    >
                      <ArrowLeft size={16} /> Voltar
                    </button>
                    <button
                      type="button"
                      onClick={handleFinishLLMSetup}
                      disabled={savingDefault}
                      className="flex-1 flex items-center justify-center gap-2 py-3 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white rounded-2xl font-black text-sm uppercase tracking-widest transition-all"
                    >
                      {savingDefault ? <Loader2 size={16} className="animate-spin" /> : <Sparkles size={16} />}
                      Continuar
                    </button>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* ── STEP 1: CHAT ──────────────────────────────────────────────── */}
          {step === 1 && (
            <div className="flex-1 flex flex-col h-full animate-in fade-in duration-500 overflow-hidden">
              <div className="flex-1 overflow-y-auto p-8 space-y-6">
                {messages.map((msg, idx) => (
                  <div key={idx} className={`flex gap-4 max-w-[85%] ${msg.role === 'user' ? 'ml-auto flex-row-reverse' : ''}`}>
                    <div className={`w-10 h-10 rounded-full flex-shrink-0 flex items-center justify-center ${msg.role === 'assistant' ? 'bg-indigo-600 text-white' : 'bg-slate-800 text-slate-300'}`}>
                      {msg.role === 'assistant' ? <Bot size={20} /> : <User size={20} />}
                    </div>
                    <div className={`p-5 rounded-3xl text-sm leading-relaxed ${msg.role === 'assistant' ? 'bg-slate-800 text-slate-200 rounded-tl-sm' : 'bg-indigo-500 text-white rounded-tr-sm'}`}>
                      {msg.content}
                    </div>
                  </div>
                ))}
                {isTyping && (
                  <div className="flex gap-4 max-w-[85%]">
                    <div className="w-10 h-10 rounded-full flex-shrink-0 flex items-center justify-center bg-indigo-600 text-white">
                      <Bot size={20} />
                    </div>
                    <div className="p-5 rounded-3xl bg-slate-800 text-slate-200 rounded-tl-sm flex items-center gap-2">
                      <div className="w-2 h-2 bg-indigo-400 rounded-full animate-bounce" />
                      <div className="w-2 h-2 bg-indigo-400 rounded-full animate-bounce delay-100" />
                      <div className="w-2 h-2 bg-indigo-400 rounded-full animate-bounce delay-200" />
                    </div>
                  </div>
                )}
                <div ref={chatEndRef} />
              </div>
              <div className="p-6 bg-slate-950/50 border-t border-slate-800">
                <form onSubmit={handleSendMessage} className="relative flex items-center">
                  <input
                    type="text"
                    value={inputMessage}
                    onChange={e => setInputMessage(e.target.value)}
                    placeholder="Responda ao Agente Orquestrador..."
                    disabled={isTyping}
                    className="w-full bg-slate-900 border border-slate-700 rounded-full py-4 pl-6 pr-16 text-slate-200 focus:outline-none focus:border-indigo-500 transition-colors disabled:opacity-50"
                  />
                  <button
                    type="submit"
                    disabled={!inputMessage.trim() || isTyping}
                    className="absolute right-2 p-3 bg-indigo-600 text-white rounded-full hover:bg-indigo-500 disabled:opacity-50 transition-colors"
                  >
                    <Send size={18} />
                  </button>
                </form>
              </div>
            </div>
          )}

          {/* ── STEP 2: BLUEPRINT REVIEW ───────────────────────────────────── */}
          {step === 2 && blueprint && (
            <div className="flex-1 flex flex-col p-12 overflow-y-auto animate-in fade-in slide-in-from-right-4 duration-700">
              <div className="flex items-center gap-2 text-emerald-400 font-black text-[10px] uppercase tracking-widest mb-4">
                <CheckCircle2 size={14} /> Blueprint Gerado
              </div>
              <h3 className="text-3xl font-black text-white tracking-tighter mb-2 italic">{blueprint.org_name}</h3>
              <p className="text-slate-400 mb-8 leading-relaxed text-sm">
                Revise os departamentos e agentes que serão criados automaticamente.
              </p>
              <div className="space-y-4 mb-auto">
                {blueprint.departments?.map((dept: any, i: number) => (
                  <div key={i} className="bg-slate-950 border border-slate-800 rounded-3xl p-6">
                    <div className="flex items-center gap-3 mb-4">
                      <div className="p-2 bg-indigo-500/10 rounded-lg text-indigo-400"><GitFork size={18} /></div>
                      <span className="font-black text-white uppercase text-xs tracking-widest">{dept.name}</span>
                    </div>
                    <div className="space-y-3">
                      {dept.teams?.map((team: any, j: number) => (
                        <div key={j} className="flex items-center justify-between pl-4 border-l border-slate-800">
                          <div>
                            <div className="text-xs font-bold text-slate-300">{team.name}</div>
                            <div className="text-[10px] text-slate-500 flex items-center gap-2 mt-1">
                              <Users size={10} /> {(team.agents ?? []).join(', ')}
                            </div>
                          </div>
                          <CheckCircle2 size={14} className="text-emerald-500" />
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
              <div className="flex gap-4 mt-10">
                <button
                  onClick={() => {
                    setStep(1);
                    setMessages(prev => [
                      ...prev,
                      { role: 'user', content: 'Gostaria de ajustar a estrutura.' },
                      { role: 'assistant', content: 'Claro! Me diga o que você gostaria de mudar.' },
                    ]);
                  }}
                  className="flex-1 py-4 border border-slate-700 rounded-2xl text-slate-300 font-bold text-xs uppercase hover:bg-slate-800 transition-all"
                >
                  Fazer Ajustes
                </button>
                <button
                  onClick={handleConfirmBlueprint}
                  disabled={confirmingBlueprint}
                  className="flex-[2] py-4 bg-indigo-600 text-white rounded-2xl font-black text-xs uppercase tracking-widest hover:bg-indigo-500 transition-all shadow-xl shadow-indigo-500/20"
                >
                  {confirmingBlueprint ? 'Criando Empresa...' : 'Confirmar e Criar Empresa'}
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

const SidebarStep = ({ num, label, active, done, children }: {
  num: number; label: string; active: boolean; done: boolean; children?: React.ReactNode;
}) => (
  <div className={`transition-all ${active ? 'scale-105 origin-left' : 'opacity-50'}`}>
    <div className="flex items-center gap-4">
      <div className={`w-8 h-8 rounded-full border-2 flex items-center justify-center text-xs font-black shrink-0 ${
        done ? 'bg-indigo-500 text-white border-indigo-500' : active ? 'border-indigo-400 text-indigo-400' : 'border-slate-600 text-slate-600'
      }`}>
        {done ? <CheckCircle2 size={16} /> : num}
      </div>
      <span className={`text-xs font-black uppercase tracking-widest ${active || done ? 'text-white' : 'text-slate-500'}`}>{label}</span>
    </div>
    {children}
  </div>
);

export default OnboardingView;
