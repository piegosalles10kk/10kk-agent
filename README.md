# 10 KK AI Company OS

Sistema local para montar uma empresa de agentes com departamentos, equipes,
agentes, workflows, chats, orcamento por tokens, ITIL, observabilidade e
ferramentas controladas.

Esta base implementa as primeiras entregas da Sprint-Mae: fundacao tecnica,
Settings de LLMs com Model Registry, Nucleo Organizacional, Chats com
Treinamento, Budget Engine e Workflow Runtime.

## Estado Atual

Entregue:

- Monorepo com `backend`, `frontend` e `litellm`.
- Docker Compose com FastAPI, React/Vite, PostgreSQL, Redis, Qdrant e LiteLLM.
- Backend com `/health` e `/settings`.
- Settings > LLM Providers com cadastro, validacao mockada, sincronizacao de
  modelos, modelo padrao e mascara de API key.
- API de LLM Providers/Models com adapters para OpenAI, Anthropic, Gemini,
  DeepSeek, Ollama e OpenAI-compatible.
- Organization com CRUD de organizacoes, departamentos, equipes, cargos,
  agentes e relacao de supervisor.
- Agentes vinculados a equipe, cargo e modelo validado do Model Registry.
- Arvore organizacional navegavel no frontend.
- Teams & Chats com chat operacional de agente/equipe.
- Training Chat com sessoes de treinamento e versoes append-only de prompt.
- Budget com limite semanal, alocacoes, eventos de uso de tokens, dashboard e
  bloqueio de execucao nao critica por hard limit.
- Canvas com React Flow, graph_versions, WorkflowRun, AgentRun, ToolCall e
  ExecutionEvent.
- Checks de PostgreSQL, Redis e Qdrant.
- Frontend com Command Center e sidebar dos modulos principais.
- Testes unitarios backend e frontend.
- Testes E2E Playwright para Command Center, Settings de LLMs e Organization.

Ainda nao implementado:

- Human-in-the-loop, ITIL, Scheduler, RAG, MCP, QA Browser, SSH e Policy Engine.

## Documentacao

- [uso.md](uso.md): como subir, testar, parar e operar localmente.
- [config.md](config.md): variaveis de ambiente, portas, servicos e LiteLLM.
- [sprints.md](sprints.md): Sprint-Mae, regras, ordem de implementacao e DoD global.

## Stack

Backend:

- FastAPI
- SQLAlchemy
- PostgreSQL
- Redis
- Qdrant

Frontend:

- React
- Vite
- Tailwind
- Zustand
- React Flow
- Lucide React

Infra local:

- Docker Compose
- LiteLLM gateway
- Playwright Chromium para E2E

## Subir Localmente

```powershell
docker compose up -d --build
```

URLs principais:

- Frontend: http://localhost:5173
- Backend API: http://localhost:8000
- Healthcheck: http://localhost:8000/health
- Qdrant: http://localhost:6333
- LiteLLM: http://localhost:4000

## Verificacao Rapida

```powershell
Invoke-RestMethod http://localhost:8000/health
```

O campo `ok` deve retornar `true`.

## Comandos de Teste

Backend:

```powershell
python -m pytest backend/tests
```

Frontend:

```powershell
cd frontend
npm test
npm run build
npm run test:e2e
```

## Proximo Sprint

O proximo passo natural e a Sprint 6: Human-in-the-Loop e Aprovacoes.

Objetivo:

- Criar HumanQuestion, ApprovalRequest e WorkflowInterrupt.
- Pausar workflow aguardando humano.
- Retomar execucao apos resposta/aprovacao.
