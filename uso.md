# Uso Local

Este guia mostra como operar a base local do 10 KK AI Company OS.

## Requisitos

- Docker Desktop rodando.
- Node.js instalado para desenvolvimento frontend fora do Docker.
- Python instalado para desenvolvimento backend fora do Docker.
- PowerShell no Windows.

## Subir Tudo Com Docker

Na raiz do projeto:

```powershell
docker compose up -d --build
```

Depois acesse:

- Frontend: http://localhost:5173
- Backend: http://localhost:8000
- Healthcheck: http://localhost:8000/health

## Ver Status Dos Containers

```powershell
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
```

Containers esperados:

- `10kkagent-frontend-1`
- `10kkagent-backend-1`
- `10kkagent-postgres-1`
- `10kkagent-redis-1`
- `10kkagent-qdrant-1`
- `10kkagent-litellm-1`

## Validar Healthcheck

```powershell
Invoke-RestMethod http://localhost:8000/health | ConvertTo-Json -Depth 5
```

Resposta esperada:

```json
{
  "ok": true,
  "app": "10 KK AI Company OS",
  "environment": "local",
  "services": {
    "postgres": { "ok": true, "detail": "connected" },
    "redis": { "ok": true, "detail": "connected" },
    "qdrant": { "ok": true, "detail": "ready" }
  }
}
```

## Parar A Stack

```powershell
docker compose down
```

Para remover volumes locais tambem:

```powershell
docker compose down -v
```

Use `-v` com cuidado, porque remove dados do PostgreSQL, Redis e Qdrant.

## Rodar Backend Fora Do Docker

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

Se o backend rodar fora do Docker, ele usa por padrao:

- PostgreSQL em `localhost:5432`
- Redis em `localhost:6379`
- Qdrant em `localhost:6333`

## Rodar Frontend Fora Do Docker

```powershell
cd frontend
npm install
npm run dev
```

O frontend fica em:

```text
http://localhost:5173
```

## Testes

Backend:

```powershell
python -m pytest backend/tests
```

Frontend unitario:

```powershell
cd frontend
npm test
```

Build frontend:

```powershell
cd frontend
npm run build
```

E2E com Playwright:

```powershell
cd frontend
npm run test:e2e
```

Se o Chromium ainda nao estiver instalado:

```powershell
cd frontend
npx playwright install chromium
```

## Fluxo De Trabalho Recomendado

1. Suba a stack com `docker compose up -d --build`.
2. Confira `/health`.
3. Trabalhe no backend ou frontend.
4. Rode testes unitarios.
5. Rode E2E quando mexer em navegacao ou UI.
6. Rebuild Docker antes de considerar a entrega pronta.

