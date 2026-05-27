import { Bot, Code2, Server, Zap } from "lucide-react";

export function GuideView() {
  return (
    <div className="mx-auto max-w-4xl pb-12">
      <header className="mb-8">
        <h1 className="text-3xl font-bold tracking-tight text-slate-900">Guia da Plataforma 10KK</h1>
        <p className="mt-2 text-lg text-slate-600">
          Como dominar o AI Company OS, orquestrar equipes virtuais e automatizar sua infraestrutura.
        </p>
      </header>

      <div className="space-y-8">
        {/* Section 1 */}
        <section className="rounded-xl border border-line bg-white p-6 shadow-sm">
          <div className="flex items-center gap-3 border-b border-line pb-4">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
              <Bot className="h-5 w-5" />
            </div>
            <h2 className="text-xl font-semibold">1. A IA Gerente (Platform AI)</h2>
          </div>
          <div className="mt-4 space-y-4 text-slate-700 leading-relaxed">
            <p>
              A <strong>Platform AI</strong> atua com a postura de um Staff Engineer (SRE). Ela não é um chatbot comum que apenas responde perguntas. Ela é uma <strong>Orquestradora Analítica</strong>.
            </p>
            <ul className="list-inside list-disc space-y-2 ml-2">
              <li><strong>Não crie tickets manualmente:</strong> Peça para a IA no chat: <em>"Crie um projeto X e acione a equipe de Dev"</em>. Ela empacota o ticket e envia para o Kanban.</li>
              <li><strong>Proatividade:</strong> Ela roda em background a cada 60s monitorando o quadro. Se um Dev travar, ela manda mensagem para você alertando.</li>
              <li><strong>Resolução Profunda:</strong> Ao analisar um erro, ela vai direto à "Root Cause". Se um sistema externo falhou e seu backend escondeu o erro, ela vai identificar o bug técnico e dar o resumo direto.</li>
            </ul>
          </div>
        </section>

        {/* Section 2 */}
        <section className="rounded-xl border border-line bg-white p-6 shadow-sm">
          <div className="flex items-center gap-3 border-b border-line pb-4">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-emerald-50 text-emerald-600">
              <Server className="h-5 w-5" />
            </div>
            <h2 className="text-xl font-semibold">2. Remote Ops & Infraestrutura</h2>
          </div>
          <div className="mt-4 space-y-4 text-slate-700 leading-relaxed">
            <p>Sua infraestrutura de servidores está conectada diretamente ao chat.</p>
            <div className="rounded-md bg-slate-50 p-4 text-sm font-mono text-slate-800">
              "Poderia rodar um docker ps no servidor 2.24.211.153 via ssh?"
            </div>
            <ul className="list-inside list-disc space-y-2 ml-2">
              <li>Se o IP não estiver cadastrado, a IA o cadastra automaticamente (via chaves SSH padrão).</li>
              <li>Ela executa comandos reais (via SSH) e traz a saída crua do terminal direto para a conversa.</li>
              <li><strong>Monitoramento DevOps:</strong> Você pode pedir: <em>"Crie um monitor para olhar o container backend-1 a cada 60s"</em>. A plataforma criará uma rotina silenciosa no <code>scheduler</code>. Se houver anomalia, um ticket é criado para os Devs.</li>
            </ul>
          </div>
        </section>

        {/* Section 3 */}
        <section className="rounded-xl border border-line bg-white p-6 shadow-sm">
          <div className="flex items-center gap-3 border-b border-line pb-4">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-sky-50 text-sky-600">
              <Code2 className="h-5 w-5" />
            </div>
            <h2 className="text-xl font-semibold">3. Engenharia de Software Autônoma</h2>
          </div>
          <div className="mt-4 space-y-4 text-slate-700 leading-relaxed">
            <p>O 10KK cria código usando um pipeline de Governança rígido para garantir qualidade total.</p>
            <ol className="list-inside list-decimal space-y-3 ml-2">
              <li><strong>Arquitetura & Design:</strong> Os agentes recebem as diretrizes e devem criar a solução respeitando princípios SOLID (como o <em>Liskov Substitution Principle - LSP</em>).</li>
              <li><strong>Contexto (RAG & MCP):</strong> O código não é gerado às cegas. Os agentes leem o histórico do seu código usando <strong>RAG</strong> e usam servidores <strong>MCP</strong> para obter validação (ex: LSP/Compilador) antes da entrega.</li>
              <li><strong>Aprovação Humana Obrigatória:</strong> Todo código gerado trava o pipeline na fase de desenvolvimento. <strong>Nada vai para QA ou Produção sem que você aprove explicitamente na aba 'Human Approval'.</strong></li>
              <li><strong>QA e Review:</strong> Após sua aprovação, o QA revisa garantindo que a arquitetura não quebrou os padrões e fecha o ticket.</li>
            </ol>
          </div>
        </section>

        {/* Section 4 */}
        <section className="rounded-xl border border-amber-200 bg-amber-50 p-6 shadow-sm">
          <div className="flex items-center gap-3 border-b border-amber-200 pb-4">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-amber-100 text-amber-600">
              <Zap className="h-5 w-5" />
            </div>
            <h2 className="text-xl font-semibold text-amber-900">Dicas e Truques (Fallback Local)</h2>
          </div>
          <div className="mt-4 space-y-4 text-amber-800 leading-relaxed">
            <p>
              A plataforma é construída para rodar com modelos híbridos. Recomendamos o uso do <strong>DeepSeek Pro</strong> para a IA Gerente (para orquestração em formato JSON impecável).
            </p>
            <p>
              Porém, para tarefas pesadas ou agentes de desenvolvimento (peões), você pode configurar para usarem modelos locais pesados (como o <strong>Gemma 4B</strong> via Ollama local).
            </p>
            <p className="font-medium">
              O sistema possui uma engine de "Fallback Léxico". Se o Gemma se confundir e retornar texto em vez de um JSON estruturado, a plataforma absorve o impacto e formata o resultado no chat sem quebrar o sistema!
            </p>
          </div>
        </section>
      </div>
    </div>
  );
}
