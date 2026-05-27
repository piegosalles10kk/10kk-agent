# Sprint-Mae - 10 KK AI Company OS

Este documento e o plano mestre de implementacao do 10 KK AI Company OS.
A ideia e construir tudo em uma sprint unica usando IA, mas com entregas
internas ordenadas e verificaveis.

## Regra Da Sprint-Mae

- Construir rapido.
- Testar sempre.
- Nao polir antes de integrar.
- Nao quebrar sprint anterior.
- Toda feature nova precisa estar ligada ao nucleo do sistema.

## Nucleos Obrigatorios

Tudo deve orbitar em torno destes nucleos:

- Organization
- Department
- Team
- Agent
- LLM Provider
- LLM Model
- WorkflowRun
- AgentRun
- ToolCall
- ExecutionEvent
- Budget
- ITIL Record
- Policy Check
- Audit Log

## Comando Padrao Ao Final De Cada Sprint

```powershell
docker compose up -d --build
Invoke-RestMethod http://localhost:8000/health | ConvertTo-Json -Depth 5
python -m pytest backend/tests
cd frontend
npm test
npm run build
npm run test:e2e
```

## Sprint 0 - Fundacao Tecnica

Status: entregue.

Objetivo: garantir que o projeto local sobe e tem base para evoluir.

Entregue:

- Monorepo backend/frontend/litellm.
- Docker Compose.
- FastAPI.
- React/Vite.
- PostgreSQL.
- Redis.
- Qdrant.
- LiteLLM.
- Healthcheck.
- Settings basico.
- Command Center inicial.
- Testes backend.
- Testes frontend.
- Playwright E2E.

Criterios de aceite:

- `docker compose up -d --build` funciona.
- `/health` retorna `ok: true`.
- Frontend abre em `localhost:5173`.
- Backend abre em `localhost:8000`.
- Testes passam.

## Sprint 1 - Settings De LLMs E Model Registry

Status: entregue.

Objetivo: criar a area de configuracao de LLMs cloud e locais.

Providers suportados:

- OpenAI.
- Claude / Anthropic.
- Gemini.
- DeepSeek.
- Local / Ollama.
- Custom OpenAI-Compatible.

Escopo frontend em `Settings > LLM Providers`:

- Lista de provedores.
- Cadastro de API key.
- Cadastro de base URL.
- Botao validar.
- Botao sincronizar modelos.
- Status do provider.
- Lista dinamica de modelos.
- Modelo padrao.
- Ativar/desativar provider.
- Ativar/desativar modelo.

Regras de validacao:

- Receber API key ou endpoint.
- Testar na provedora.
- Se valido, buscar modelos disponiveis.
- Salvar modelos no banco.
- Nunca retornar API key em texto plano.
- Exibir apenas `masked_api_key`.

Backend:

- Tabelas: `llm_providers`, `llm_models`, `llm_provider_validation_runs`,
  `llm_model_sync_runs`.
- Adapters: `OpenAIProviderAdapter`, `AnthropicProviderAdapter`,
  `GeminiProviderAdapter`, `DeepSeekProviderAdapter`, `OllamaProviderAdapter`,
  `CustomOpenAICompatibleAdapter`.

Endpoints:

```text
GET    /api/settings/llm/providers
POST   /api/settings/llm/providers
GET    /api/settings/llm/providers/{provider_id}
PATCH  /api/settings/llm/providers/{provider_id}
DELETE /api/settings/llm/providers/{provider_id}

POST   /api/settings/llm/providers/{provider_id}/validate
POST   /api/settings/llm/providers/{provider_id}/sync-models

GET    /api/settings/llm/models
PATCH  /api/settings/llm/models/{model_id}
POST   /api/settings/llm/models/{model_id}/set-default
```

Casos de uso:

- UC-LLM-001: configurar OpenAI.
- UC-LLM-002: configurar Claude.
- UC-LLM-003: configurar Gemini.
- UC-LLM-004: configurar DeepSeek.
- UC-LLM-005: configurar Local/Ollama.

TDD backend:

- `test_create_llm_provider`
- `test_provider_requires_type`
- `test_api_key_is_encrypted`
- `test_api_key_never_returns_plaintext`
- `test_mask_api_key`
- `test_validate_openai_provider_success`
- `test_validate_anthropic_provider_success`
- `test_validate_gemini_provider_success`
- `test_validate_deepseek_provider_success`
- `test_validate_ollama_provider_success`
- `test_invalid_key_marks_provider_invalid`
- `test_sync_models_creates_models`
- `test_sync_models_updates_existing_models`
- `test_sync_models_marks_removed_models_unavailable`
- `test_set_default_model`
- `test_only_one_default_model_per_provider`

TDD frontend:

- `test_settings_llm_page_renders`
- `test_provider_card_renders_status`
- `test_provider_modal_validates_required_fields`
- `test_validate_button_shows_loading`
- `test_model_list_renders_discovered_models`
- `test_set_default_model_button`

E2E:

- `test_user_opens_llm_settings`
- `test_user_configures_mock_provider`
- `test_user_validates_provider`
- `test_user_sees_discovered_models`
- `test_user_sets_default_model`

Criterios de aceite:

- Usuario cadastra provider.
- Usuario valida chave.
- Modelos sao descobertos dinamicamente.
- Modelos ficam no banco.
- API key nao vaza.
- Provider invalido nao pode ser usado.
- Testes passam.

## Sprint 2 - Nucleo Organizacional

Status: entregue.

Objetivo: criar a empresa artificial com organizacoes, departamentos, equipes,
cargos e agentes.

Entidades:

- Organization.
- Department.
- Team.
- Role.
- Agent.
- AgentProfile.
- AgentSupervisorRelation.

Regra central:

- Nenhum agente existe solto.
- Todo agente pertence a uma equipe.
- Toda equipe pertence a um departamento.
- Todo departamento pertence a uma organizacao.

Tabelas:

- `organizations`
- `departments`
- `teams`
- `roles`
- `agents`
- `agent_profiles`
- `agent_supervisor_edges`

Endpoints:

```text
/api/organizations
/api/departments
/api/teams
/api/roles
/api/agents
/api/organizations/{id}/tree
```

Frontend:

- Pagina Organization.
- Arvore organizacional.
- Cards de departamentos, equipes e agentes.
- Modais de criacao.
- Detalhe do agente.
- Selecao de superior.

Casos de uso:

- UC-ORG-001: criar empresa.
- UC-ORG-002: criar departamento.
- UC-ORG-003: criar equipe.
- UC-ORG-004: criar agente.
- UC-ORG-005: definir superior.

Criterios de aceite:

- Usuario monta Organization > Department > Team > Agent.
- Agente usa modelo validado.
- Arvore aparece no frontend.
- Relacao de supervisao funciona.
- Testes passam.

## Sprint 3 - Chat Operacional E Chat De Treinamento

Status: entregue.

Objetivo: permitir conversar com agentes, equipes e treinar agentes por chat.

Tipos:

- Operational Chat.
- Training Chat.

Tabelas:

- `chat_threads`
- `chat_messages`
- `chat_participants`
- `agent_training_sessions`
- `agent_training_messages`
- `agent_prompt_versions`
- `agent_instruction_memory`

Endpoints:

```text
GET    /api/chats
POST   /api/chats
GET    /api/chats/{id}/messages
POST   /api/chats/{id}/messages

POST   /api/agents/{id}/training-sessions
POST   /api/training-sessions/{id}/messages
POST   /api/training-sessions/{id}/summarize
GET    /api/agents/{id}/prompt-versions
```

Criterios de aceite:

- Chat operacional funciona.
- Chat de treinamento funciona.
- Prompt e versionado.
- Historico fica salvo.
- Testes passam.

## Sprint 4 - Budget Engine E Economia De Tokens

Status: entregue.

Objetivo: controlar orcamento da empresa por tokens.

Distribuir orcamento por:

- Empresa.
- Departamento.
- Equipe.
- Agente.
- Workflow.
- Cron.

Tabelas:

- `company_budgets`
- `budget_periods`
- `budget_allocations`
- `token_usage_events`
- `budget_decisions`
- `budget_alerts`
- `budget_overrides`
- `agent_performance_reviews`

Criterios de aceite:

- Toda chamada LLM gera `token_usage_event`.
- Dashboard mostra consumo.
- Soft limit alerta.
- Hard limit bloqueia.
- Gestor consegue tomar decisoes economicas.
- Testes passam.

## Sprint 5 - WorkflowRun, Canvas E Runtime

Status: entregue.

Objetivo: criar workflows visuais e executa-los.

Nos React Flow:

- Input.
- Agent.
- Team.
- Tool.
- Approval.
- Output.
- ITIL.
- Browser.
- RemoteOps.

Tabelas:

- `graphs`
- `graph_versions`
- `workflow_runs`
- `agent_runs`
- `tool_calls`
- `execution_events`
- `workflow_edges`
- `workflow_nodes`

Criterios de aceite:

- Canvas cria workflow.
- Workflow salva versao.
- Workflow executa.
- Logs aparecem.
- Execucao e rastreavel.
- Testes passam.

## Sprint 6 - Human-in-the-Loop E Aprovacoes

Objetivo: permitir que agentes pausem para perguntar ao humano ou pedir
aprovacao.

Tabelas:

- `human_questions`
- `approval_requests`
- `approval_decisions`
- `workflow_interrupts`

Criterios de aceite:

- Workflow pausa.
- Usuario responde.
- Workflow retoma.
- Acoes sensiveis exigem aprovacao.
- Tudo gera log.

## Sprint 7 - ITIL / Service Management

Objetivo: criar modulo ITIL nativo.

Tabelas:

- `incidents`
- `problems`
- `change_requests`
- `service_requests`
- `runbooks`
- `runbook_steps`
- `sla_policies`
- `postmortems`
- `operational_events`

Paginas:

- ITIL Dashboard.
- Incidents.
- Problems.
- Changes.
- Service Requests.
- Runbooks.
- Postmortems.

Criterios de aceite:

- Falhas viram incidentes.
- Acoes sensiveis viram changes.
- Pedidos viram service requests.
- Runbooks funcionam.
- ITIL aparece na UI.

## Sprint 8 - Scheduler, Crons E Rotinas

Objetivo: criar agendas recorrentes.

Tabelas:

- `scheduled_jobs`
- `cron_triggers`
- `job_runs`
- `job_retry_policies`
- `recurring_workflows`
- `agent_routines`

Criterios de aceite:

- Usuario cria cron.
- Cron executa workflow/runbook.
- Jobs tem historico.
- Budget pode pausar jobs.
- Falhas viram incidentes.

## Sprint 9 - RAG E Repositorios

Objetivo: permitir que agentes consultem repositorios e documentos locais.

Tabelas:

- `repositories`
- `rag_indexes`
- `rag_documents`
- `rag_chunks`
- `rag_retrievals`
- `embedding_jobs`

Criterios de aceite:

- Usuario indexa repo.
- Agente usa RAG.
- Fonte e score ficam salvos.
- Qdrant funciona.

## Sprint 10 - MCP Local E File Tools

Objetivo: permitir que agentes leiam, proponham alteracoes e apliquem patches
com aprovacao.

Tabelas:

- `mcp_servers`
- `mcp_tools`
- `mcp_tool_permissions`
- `file_operation_logs`
- `patch_requests`
- `patch_reviews`

Criterios de aceite:

- Agente le arquivos permitidos.
- Escrita exige aprovacao.
- Diff aparece na UI.
- Tudo gera audit log.

## Sprint 11 - QA Browser Com Chromium/Playwright

Objetivo: criar equipe de QA capaz de navegar e executar roteiros de teste.

Tabelas:

- `browser_test_plans`
- `browser_test_cases`
- `browser_test_steps`
- `browser_test_runs`
- `browser_sessions`
- `browser_artifacts`
- `browser_console_logs`
- `browser_network_logs`

Criterios de aceite:

- QA cria roteiro.
- Playwright roda Chromium.
- Evidencias sao salvas.
- Falhas viram incidentes.

## Sprint 12 - RemoteOps / SSH Controlado

Objetivo: monitorar VPS e containers via SSH com seguranca.

Tabelas:

- `remote_hosts`
- `remote_credentials_refs`
- `remote_access_policies`
- `remote_command_templates`
- `remote_command_runs`
- `container_health_checks`

Criterios de aceite:

- Chave SSH nao vai para LLM.
- Comandos sao allowlisted.
- Checks read-only funcionam.
- Restart exige aprovacao.
- Logs ficam salvos.

## Sprint 13 - Cyber Department, Red Team E Blue Team

Objetivo: criar equipes de Cyber com escopo seguro.

Tabelas:

- `security_scopes`
- `security_findings`
- `risk_reports`
- `red_team_runs`
- `blue_team_runs`
- `mitigation_tasks`
- `authorized_targets`

Criterios de aceite:

- Red Team exige escopo.
- Blue Team recebe findings.
- Findings criticos viram incidentes.
- Cyber pode usar modelos robustos.

## Sprint 14 - Hiring, Firing E Criacao Organica

Objetivo: permitir que gestores criem, suspendam, demitam agentes e proponham
novos departamentos.

Tabelas:

- `agent_hiring_requests`
- `agent_termination_requests`
- `agent_suspensions`
- `department_proposals`
- `capacity_reports`
- `bottleneck_reports`
- `agent_factory_runs`

Criterios de aceite:

- Gestores propoem contratacao.
- Gestores propoem demissao/suspensao.
- Gestores propoem departamentos.
- Aprovacao controla acoes sensiveis.
- Agentes sao arquivados, nao deletados.

## Sprint 15 - Policy Engine E Auditoria

Objetivo: garantir governanca.

Tabelas:

- `policies`
- `policy_rules`
- `policy_checks`
- `permissions`
- `agent_permissions`
- `approval_policies`
- `audit_logs`
- `sensitive_actions`

Criterios de aceite:

- Toda tool sensivel passa por policy.
- Agente nao escala privilegio.
- Audit log e append-only.
- Acoes criticas exigem aprovacao.

## Sprint 16 - Observability E Command Center Completo

Objetivo: dar visao completa da empresa de agentes.

Telas:

- Command Center.
- Budget Dashboard.
- Agent Performance.
- Workflow Runs.
- ITIL Overview.
- Scheduler Overview.
- RemoteOps Health.
- Browser Test Reports.
- LLM Usage.
- Worker Health.

Criterios de aceite:

- Command Center e util.
- Budget visivel.
- Performance visivel.
- Falhas visiveis.
- Sistema parece produto real.

## Sprint 17 - Design Decente E UX Final

Objetivo: transformar a interface em um produto usavel.

Instrucoes:

- Sidebar fixa.
- Topbar contextual.
- Cards com hierarquia clara.
- Estados vazios bons.
- Loading skeletons.
- Toasts.
- Modais consistentes.
- Tabelas filtraveis.
- Badges de status.
- Cores por prioridade.
- Layout responsivo.

Criterios de aceite:

- UI nao parece prototipo quebrado.
- Navegacao clara.
- Estados vazios bons.
- Usuario entende o sistema.

## Sprint 18 - Hardening Final E Entrega

Objetivo: fechar o projeto para uso local real.

Revisar:

- Migrations.
- Seeds.
- Docs.
- `.env.example`.
- Docker Compose.
- Logs.
- Erros.
- Retries.
- Timeouts.
- Validacoes.
- Seguranca.
- Testes.

Seeds obrigatorios:

- Organization: 10 KK AI Company.
- Departments: Architecture, QA, Cyber, DevOps.
- Teams: Backend Architecture, Browser QA, Red Team, Blue Team, VPS Monitoring.
- Agents: Company Manager, QA Manager, Browser Tester, Cyber Red Lead,
  Cyber Blue Lead, DevOps Monitor.

Documentacao final:

- `README.md`
- `uso.md`
- `config.md`
- `architecture.md`
- `testing.md`
- `security.md`
- `sprints.md`

Criterios de aceite final:

- `docker compose up -d --build` funciona.
- Healthcheck ok.
- Usuario configura provider LLM.
- Usuario cria empresa/equipes/agentes.
- Usuario treina agente.
- Usuario define orcamento.
- Usuario cria workflow.
- Workflow executa.
- Agente pergunta humano.
- ITIL funciona.
- Cron funciona.
- QA Browser funciona.
- RemoteOps read-only funciona.
- Budget bloqueia consumo.
- Hiring/Firing funciona.
- Policy bloqueia acoes sensiveis.
- Command Center mostra tudo.
- Testes passam.
- Documentacao atualizada.

## Definition Of Done Global

O projeto esta pronto quando este fluxo funcionar:

1. Usuario sobe sistema local.
2. Usuario configura OpenAI, Claude, Gemini, DeepSeek ou Ollama.
3. Sistema valida key e descobre modelos.
4. Usuario cria organizacao.
5. Usuario cria departamentos.
6. Usuario cria equipes.
7. Usuario cria agentes.
8. Usuario treina agentes por chat.
9. Usuario define orcamento semanal de tokens.
10. Gestor distribui orcamento.
11. Usuario cria workflow no canvas.
12. Agente executa workflow.
13. Agente pode perguntar ao humano.
14. Agente pode abrir incidente ITIL.
15. Scheduler pode rodar rotinas.
16. QA Agent pode abrir Chromium e executar teste.
17. DevOps Agent pode verificar VPS via SSH controlado.
18. Cyber pode operar com Red Team e Blue Team em escopo autorizado.
19. Gestor pode propor contratacao.
20. Gestor pode propor suspensao/demissao.
21. Policy Engine bloqueia acoes sensiveis.
22. Audit Log registra tudo.
23. Command Center mostra saude geral.

## Prompt Mestre Para IA Implementadora

Use este prompt como comando geral:

```text
Voce e o engenheiro principal do projeto 10 KK AI Company OS.

Construa o projeto completo seguindo as sprints abaixo, em ordem, usando TDD.

Contexto atual:
- A Sub-Sprint 0 ja foi entregue.
- O projeto possui backend FastAPI, frontend React/Vite, PostgreSQL, Redis,
  Qdrant, LiteLLM e Docker Compose.
- Backend ja possui /health e /settings.
- Frontend ja possui Command Center e sidebar.
- Existem testes backend, frontend e Playwright E2E.

Regras obrigatorias:
1. Nao quebre funcionalidades ja existentes.
2. Antes de implementar cada modulo, crie ou atualize testes.
3. Use mocks para chamadas LLM e provedores cloud.
4. Nunca chame provedores reais em testes.
5. API keys devem ser criptografadas.
6. API keys nunca retornam em texto plano.
7. Toda chamada LLM deve gerar token_usage_event.
8. Toda execucao deve estar ligada a WorkflowRun.
9. Toda acao de agente deve gerar ExecutionEvent.
10. Toda ferramenta sensivel deve passar pelo Policy Engine.
11. Toda acao sensivel deve exigir ApprovalRequest.
12. Toda falha critica deve gerar Incident.
13. Toda mudanca sensivel deve gerar Change Request.
14. Agentes nao podem escalar seus proprios privilegios.
15. Agentes nao podem executar SSH arbitrario.
16. Escrita em arquivos exige diff e aprovacao.
17. Agentes sao arquivados, nunca deletados definitivamente.
18. O sistema deve continuar subindo com docker compose up -d --build.
19. Todos os testes devem passar ao final de cada sprint.

Ordem de implementacao:
1. Settings de LLMs e Model Registry.
2. Nucleo Organizacional.
3. Chat Operacional e Treinamento.
4. Budget Engine.
5. WorkflowRun, Canvas e Runtime.
6. Human-in-the-Loop e Aprovacoes.
7. ITIL.
8. Scheduler e Crons.
9. RAG.
10. MCP Local.
11. QA Browser com Playwright/Chromium.
12. RemoteOps/SSH Controlado.
13. Cyber Red Team e Blue Team.
14. Hiring, Firing e Criacao Organica.
15. Policy Engine e Auditoria.
16. Observability e Command Center Completo.
17. Design/UX final.
18. Hardening final, seeds e documentacao.

Ao final de cada sprint:
- Rode backend tests.
- Rode frontend tests.
- Rode build.
- Rode Playwright.
- Atualize documentacao.
- Informe o que foi entregue, o que ficou pendente e riscos.
```
