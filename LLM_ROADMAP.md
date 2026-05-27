# LLM Integration Roadmap

Roteiro completo de tudo que precisa ser implementado para o sistema funcionar com LLM real, incluindo o novo fluxo conversacional de onboarding.

---

## Estado atual

| Módulo | Status | Problema |
|---|---|---|
| `bootstrap/generate_blueprint` | ✅ LLM real | Implementado |
| `llm/adapters` (validação de keys) | ✅ LLM real | Implementado |
| **Onboarding chat** | ❌ Hardcoded | Respostas prontas, sem conversa real, blueprint gerado na primeira mensagem |
| **Confirmação do blueprint** | ❌ Sem efeito | Botão "Confirmar e Criar Empresa" não aplica nada ao projeto |
| **Chat com agentes** | ❌ Hardcoded | Resposta estática `"Agent response: received your instruction."` |
| **Resumo de training session** | ❌ Hardcoded | Concatenação de strings sem LLM |
| **RAG query** | ❌ Hardcoded | Retorna `"Sample context from RAG"` sempre |
| **Workflow execution** | ❌ Mock | Nós executam com `output="Agent node completed"` fixo |
| **Coding agent run** | ❌ Mock | Só constrói path, não executa nada |
| **Remote command** | ❌ Mock | `stdout="Command executed successfully (Mock)"` |

---

## Item 1 — Onboarding: Chat conversacional com LLM + geração condicional de blueprint

### Problema atual
O chat do onboarding funciona assim:
1. Usuário escreve qualquer coisa
2. Bot responde com mensagem fixa
3. Imediatamente chama `generate_blueprint` com o texto da mensagem
4. Gera blueprint com a descrição literal como `org_name`

### O que precisa acontecer

O chat deve ser uma conversa real com o LLM, que conduz o usuário através de perguntas estruturadas antes de gerar qualquer blueprint. O LLM mantém o contexto da conversa inteira e só gera o blueprint quando tiver coletado todas as informações necessárias.

### Informações que o LLM precisa coletar

| Campo | Descrição | Exemplo |
|---|---|---|
| `company_name` | Nome da empresa | "NovaTech Soluções" |
| `segment` | Segmento/ramo de atuação | "Software B2B para RH" |
| `program_function` | Para que serve o sistema de IA | "Automatizar triagem de candidatos e onboarding" |
| `token_budget` | Orçamento mensal em tokens (explicar o custo em R$) | "500k tokens/mês ≈ R$15/mês no Gemini Flash" |
| `team_size_target` | Quantos agentes deseja ter | "10 agentes" |
| `main_pain_points` | Principais problemas que quer resolver | "Demora no recrutamento, relatórios manuais" |
| `priority_departments` | Departamentos prioritários | "RH, Financeiro, Atendimento" |

O LLM deve fazer as perguntas de forma natural, em uma ou duas por vez, sem parecer um formulário. Ao final, quando tiver todas as informações, ele mesmo decide que está pronto e gera o blueprint.

### Fluxo esperado no backend

```
POST /api/bootstrap/sessions                    → cria sessão
POST /api/bootstrap/sessions/{id}/messages      → salva mensagem do usuário
POST /api/bootstrap/sessions/{id}/chat          → envia histórico ao LLM, retorna resposta
  └─ LLM avalia se tem dados suficientes
     ├─ Não: retorna próxima pergunta
     └─ Sim: retorna resposta + flag `blueprint_ready: true` + dados coletados
POST /api/bootstrap/sessions/{id}/generate-blueprint  → usa dados coletados pelo LLM
```

### Prompt do sistema para o LLM (onboarding)

O LLM recebe um system prompt fixo que:
- Define seu papel como consultor de estrutura organizacional
- Lista as informações que precisa coletar
- Instrui a fazer perguntas naturais em português
- Quando todas informações estiverem coletadas, responde com JSON especial:
  ```json
  {
    "type": "blueprint_ready",
    "message": "Perfeito! Tenho tudo que preciso. Gerando sua estrutura...",
    "collected_data": {
      "company_name": "...",
      "segment": "...",
      "program_function": "...",
      "token_budget": 500000,
      "token_budget_brl": 15.00,
      "team_size_target": 10,
      "main_pain_points": ["..."],
      "priority_departments": ["..."]
    }
  }
  ```
- Enquanto coleta informações, responde com:
  ```json
  {
    "type": "question",
    "message": "Pergunta natural para o usuário..."
  }
  ```

### Explicação de orçamento de tokens

O LLM deve explicar o custo quando perguntar sobre tokens, usando os preços reais do provedor configurado:

| Provedor | Modelo | Input | Output | Estimativa 500k tokens/mês |
|---|---|---|---|---|
| Gemini | gemini-2.0-flash | $0.10/1M | $0.40/1M | ~R$0,30 |
| Gemini | gemini-1.5-pro | $1.25/1M | $5.00/1M | ~R$3,75 |
| OpenAI | gpt-4o-mini | $0.15/1M | $0.60/1M | ~R$0,45 |
| OpenAI | gpt-4o | $2.50/1M | $10.00/1M | ~R$7,50 |
| Anthropic | claude-3-5-haiku | $0.80/1M | $4.00/1M | ~R$2,40 |

### Casos de uso (TDD)

```
test_onboarding_chat_first_message_returns_question
  → POST /sessions/{id}/chat com "Olá"
  → resposta do LLM deve ser type="question", não gerar blueprint

test_onboarding_chat_collects_all_fields
  → Simula conversa completa com mock do LLM
  → Após última resposta, retorna blueprint_ready=true com collected_data completo

test_onboarding_chat_explains_token_budget
  → Quando LLM pergunta sobre orçamento, a resposta inclui estimativa em R$

test_onboarding_chat_saves_messages_in_db
  → Cada mensagem (user + assistant) é salva em onboarding_messages

test_onboarding_generate_blueprint_uses_collected_data
  → Blueprint gerado usa company_name, segment, etc. coletados na conversa

test_onboarding_blueprint_not_generated_before_ready
  → Se blueprint_ready=false, endpoint de generate retorna 409

test_token_budget_explanation_varies_by_provider
  → Com provider Gemini configurado, estimativa usa preço do Gemini
```

---

## Item 2 — Confirmação do blueprint aplica a estrutura ao projeto

### Problema atual
O botão "Confirmar e Criar Empresa" chama `onComplete()` que apenas fecha o onboarding. Nada é criado no banco de dados.

### O que precisa acontecer

Ao confirmar o blueprint:
1. Aprova o blueprint (`PATCH /blueprints/{id}/approve`)
2. Aplica o blueprint (`POST /blueprints/{id}/apply`)
   - Cria `Organization` no banco
   - Cria `Department`s
   - Cria `Team`s
   - Cria `Role`s e `Agent`s
3. Redireciona para o dashboard principal com a organização já populada
4. O status `/api/bootstrap/status` deve retornar `needs_onboarding: false`

### Fluxo de aplicação (`apply_blueprint_sync` — já existe, precisa ser chamado)

```
CompanyBlueprint (status=draft)
  → PATCH /approve           → status=approved
  → POST /apply              → chama apply_blueprint_sync()
      ├─ Cria Organization
      ├─ Para cada dept:  Cria Department
      ├─ Para cada team:  Cria Team
      └─ Para cada agent: Cria Role + Agent (com model_id do default LLM)
  → blueprint.status = applied
  → CompanyBootstrapRun.status = completed
  → Frontend: redireciona para /dashboard ou atualiza status
```

### Estado do `apply_blueprint_sync`

A função já existe em `bootstrap/service.py` e está funcional. O problema é que o frontend não a chama. Precisa:
- Frontend: após confirmar, chamar approve + apply em sequência
- Frontend: mostrar loading durante a criação
- Frontend: ao finalizar, chamar `onComplete()` que redireciona para o app principal

### Casos de uso (TDD)

```
test_apply_blueprint_creates_organization
  → POST /blueprints/{id}/apply
  → Organization com nome do blueprint existe no banco

test_apply_blueprint_creates_departments_and_teams
  → Departments e Teams criados conforme blueprint.departments

test_apply_blueprint_creates_agents_with_default_model
  → Agents criados com model_id do modelo default configurado

test_apply_blueprint_without_model_creates_agents_without_model
  → Se nenhum model configurado, Agents criados sem model_id (sem falhar)

test_apply_blueprint_sets_status_applied
  → Após apply bem-sucedido, blueprint.status == "applied"

test_apply_blueprint_creates_bootstrap_run_completed
  → CompanyBootstrapRun com status="completed" e entities_created populado

test_bootstrap_status_after_apply_returns_no_onboarding
  → GET /api/bootstrap/status retorna needs_onboarding=false após apply
```

---

## Item 3 — Chat com agentes: LLM real

### Problema atual
`POST /api/chat/threads/{thread_id}/messages` retorna `"Agent response: received your instruction."` fixo para qualquer mensagem.

### O que precisa acontecer

1. Identifica o agente do thread (via `thread.agent_id`)
2. Busca o `Agent` e seu `Role` (para contexto/persona)
3. Monta histórico das últimas N mensagens do thread
4. Chama `call_llm()` com system prompt baseado no papel do agente
5. Salva resposta no banco como mensagem `assistant`

### System prompt do agente

```
Você é {agent.name}, um agente de IA com o papel de {role.name}.
Você faz parte da organização {organization.name}.
Responda de forma profissional e focada na sua área de responsabilidade.
```

### Casos de uso (TDD)

```
test_chat_message_calls_llm_and_returns_real_response
  → Com mock do call_llm retornando "resposta do LLM"
  → POST /messages retorna content="resposta do LLM"

test_chat_message_saves_both_user_and_assistant_messages
  → Após POST, GET /messages retorna 2 registros (user + assistant)

test_chat_message_includes_conversation_history
  → call_llm é chamado com histórico das últimas 20 mensagens

test_chat_message_with_no_llm_configured_returns_503
  → Sem provider configurado, retorna 503 com mensagem clara

test_chat_message_uses_agent_role_as_persona
  → System prompt contém role.name do agente
```

---

## Item 4 — Resumo de Training Session: LLM real

### Problema atual
`POST /api/chat/training-sessions/{id}/summarize` retorna concatenação de strings:
`"Training summary: " + " ".join(message.content for message in messages)`

### O que precisa acontecer

1. Coleta todas as mensagens da training session
2. Chama `call_llm()` com prompt solicitando resumo estruturado
3. Salva o resumo no campo `summary` da session
4. Retorna o resumo gerado

### Casos de uso (TDD)

```
test_summarize_calls_llm_with_messages
  → Mock do call_llm verifica que recebeu as mensagens como contexto

test_summarize_returns_llm_generated_summary
  → Resultado não começa com "Training summary:"

test_summarize_saves_to_session_summary_field
  → Após POST, GET da session retorna summary populado

test_summarize_with_empty_session_returns_400
  → Session sem mensagens retorna 400
```

---

## Item 5 — RAG Query: retrieval real

### Problema atual
`POST /api/rag/query` retorna `{"results": [{"text": "Sample context from RAG", "score": 0.95}]}` hardcoded.

### O que precisa acontecer

1. Gerar embedding da query usando o provedor configurado
2. Buscar chunks similares no Qdrant (já existe como serviço Docker)
3. Retornar os chunks reais com scores reais

### Dependências

- Qdrant já está rodando como container
- Precisa de endpoint de embedding (Gemini tem API de embedding, OpenAI também)
- Ao indexar documentos, gerar e salvar embeddings no Qdrant

### Casos de uso (TDD)

```
test_rag_query_returns_real_chunks
  → Com documento indexado, query retorna chunks do documento (não "Sample context")

test_rag_index_document_saves_chunks_to_qdrant
  → POST /rag/documents/{id}/index cria chunks no Qdrant

test_rag_query_with_no_documents_returns_empty
  → Query sem documentos indexados retorna results=[]

test_rag_query_respects_top_k
  → Parâmetro top_k limita número de resultados
```

---

## Item 6 — Workflow execution: execução real de agentes

### Problema atual
`POST /api/workflow/runs` cria um run com nós que retornam `output="Agent node completed"` fixo.

### O que precisa acontecer

Para cada nó do tipo `agent` no workflow:
1. Identifica o agente responsável pelo nó
2. Monta o prompt com base na `input_data` do nó e no papel do agente
3. Chama `call_llm()` com o contexto do workflow
4. Salva o output real no nó
5. Passa o output como input para o próximo nó

### Casos de uso (TDD)

```
test_workflow_run_agent_node_calls_llm
  → Nó tipo "agent" chama call_llm com o input_data

test_workflow_run_passes_output_to_next_node
  → Output do nó 1 aparece como contexto no nó 2

test_workflow_run_with_no_agent_skips_llm
  → Nó sem agent_id retorna output vazio sem chamar LLM

test_workflow_run_captures_llm_error_as_failed
  → LLM retorna erro → nó fica com status="failed" e error salvo
```

---

## Item 7 — Coding agent run: execução real (escopo futuro)

### Problema atual
`POST /api/coding/runs` constrói um path de worktree fictício sem executar nada.

### Nota
Este item tem dependência de infra (Git, ambiente de execução seguro). Deixar para sprint dedicado. Por ora, manter mock mas adicionar flag `is_mock: true` na resposta.

---

## Item 8 — Remote command: execução real via SSH (escopo futuro)

### Problema atual
`POST /api/remote-ops/commands` retorna `"Command executed successfully (Mock)"` sem conectar a nenhum host.

### Nota
Depende de infra SSH e política de segurança. Deixar para sprint dedicado. Por ora, manter mock mas adicionar flag `is_mock: true`.

---

## Priorização sugerida

| Prioridade | Item | Impacto | Dependências |
|---|---|---|---|
| 🔴 P0 | Item 1 — Onboarding chat conversacional com LLM | Bloqueia todo onboarding | `call_llm` já existe |
| 🔴 P0 | Item 2 — Confirmação do blueprint aplica estrutura | Sem isso o sistema fica vazio | `apply_blueprint_sync` já existe |
| 🟠 P1 | Item 3 — Chat com agentes: LLM real | Core do produto | `call_llm` já existe |
| 🟠 P1 | Item 4 — Resumo de training: LLM real | Feature de qualidade | `call_llm` já existe |
| 🟡 P2 | Item 5 — RAG Query real | Depende de Qdrant + embeddings | Qdrant já no Docker |
| 🟡 P2 | Item 6 — Workflow execution real | Complexo, multiagente | Depende de Item 3 |
| ⚪ P3 | Item 7 — Coding agent | Depende de infra Git | Sprint dedicado |
| ⚪ P3 | Item 8 — Remote command | Depende de infra SSH | Sprint dedicado |

---

## Arquivos que serão alterados por item

### Item 1 (Onboarding chat)
- `backend/app/bootstrap/routes.py` — novo endpoint `POST /sessions/{id}/chat`
- `backend/app/bootstrap/service.py` — `OnboardingOrchestrator.chat()` com prompt de coleta
- `backend/app/bootstrap/schemas.py` — `OnboardingChatRequest`, `OnboardingChatResponse`
- `frontend/src/ui/OnboardingView.tsx` — substituir `handleSendMessage` por chamada ao novo endpoint
- `frontend/src/services/bootstrap.ts` — função `chatWithSession()`
- `backend/tests/test_onboarding.py` — casos de uso do Item 1

### Item 2 (Confirmação do blueprint)
- `frontend/src/ui/OnboardingView.tsx` — botão "Confirmar" chama approve + apply
- `frontend/src/services/bootstrap.ts` — funções `approveBlueprint()`, `applyBlueprint()`
- `backend/tests/test_onboarding.py` — casos de uso do Item 2 (já cobertos parcialmente)

### Item 3 (Chat com agentes)
- `backend/app/chat/routes.py` — `create_chat_message()` chama `call_llm`
- `backend/tests/test_chat.py` — casos de uso do Item 3

### Item 4 (Resumo de training)
- `backend/app/chat/routes.py` — `summarize_training_session()` chama `call_llm`
- `backend/tests/test_chat.py` — casos de uso do Item 4

### Item 5 (RAG)
- `backend/app/rag/routes.py` — `query_rag()` usa Qdrant real
- `backend/app/rag/service.py` — geração de embeddings e busca vetorial
- `backend/tests/test_rag.py` — casos de uso do Item 5

### Item 6 (Workflow)
- `backend/app/workflow/routes.py` — `create_workflow_run()` executa nós com `call_llm`
- `backend/tests/test_workflow.py` — casos de uso do Item 6
