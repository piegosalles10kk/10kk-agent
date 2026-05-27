# Configuracao

Este documento descreve as configuracoes locais do 10 KK AI Company OS.

## Arquivos Principais

- `docker-compose.yml`: orquestra os servicos locais.
- `backend/app/core/config.py`: carrega variaveis de ambiente do backend.
- `litellm/config.yaml`: configura o gateway LiteLLM.
- `frontend/package.json`: scripts e dependencias do frontend.

## Portas

| Servico | Porta | URL |
| --- | ---: | --- |
| Frontend | 5173 | http://localhost:5173 |
| Backend API | 8000 | http://localhost:8000 |
| LiteLLM | 4000 | http://localhost:4000 |
| PostgreSQL | 5432 | localhost:5432 |
| Redis | 6379 | localhost:6379 |
| Qdrant HTTP | 6333 | http://localhost:6333 |
| Qdrant gRPC | 6334 | localhost:6334 |

## Variaveis Do Backend

Definidas no `docker-compose.yml`:

```env
APP_ENV=local
DATABASE_URL=postgresql+psycopg://company_os:company_os@postgres:5432/company_os
REDIS_URL=redis://redis:6379/0
QDRANT_URL=http://qdrant:6333
LITELLM_BASE_URL=http://litellm:4000
FRONTEND_ORIGIN=http://localhost:5173
```

Defaults fora do Docker ficam em `backend/app/core/config.py`.

## PostgreSQL

Configuracao local:

```env
POSTGRES_DB=company_os
POSTGRES_USER=company_os
POSTGRES_PASSWORD=company_os
```

URL dentro do Docker:

```text
postgresql+psycopg://company_os:company_os@postgres:5432/company_os
```

URL comum fora do Docker:

```text
postgresql+psycopg://company_os:company_os@localhost:5432/company_os
```

## Redis

Dentro do Docker:

```text
redis://redis:6379/0
```

Fora do Docker:

```text
redis://localhost:6379/0
```

## Qdrant

Dentro do Docker:

```text
http://qdrant:6333
```

Fora do Docker:

```text
http://localhost:6333
```

Endpoint usado pelo healthcheck:

```text
/readyz
```

## LiteLLM

Arquivo:

```text
litellm/config.yaml
```

Configuracao atual:

```yaml
model_list:
  - model_name: local-mock
    litellm_params:
      model: ollama/llama3.1
      api_base: http://host.docker.internal:11434

general_settings:
  master_key: sk-local-dev
```

O modelo `local-mock` aponta para Ollama rodando no host.

Para usar Ollama localmente, suba o Ollama fora do Docker e tenha o modelo
disponivel:

```powershell
ollama pull llama3.1
```

## Frontend

Variavel definida no Docker:

```env
VITE_API_BASE_URL=http://localhost:8000
```

Scripts principais:

```powershell
npm run dev
npm test
npm run build
npm run test:e2e
```

## CORS

O backend permite chamadas do frontend configurado em:

```env
FRONTEND_ORIGIN=http://localhost:5173
```

Se a porta do frontend mudar, atualize essa variavel.

## Observacoes De Seguranca

- `sk-local-dev` e apenas chave local de desenvolvimento.
- Nao use as credenciais padrao em ambiente remoto ou compartilhado.
- Chaves reais de provedores LLM nao devem ser commitadas.
- Acoes sensiveis futuras devem passar pelo Policy Engine e por aprovacao humana.

