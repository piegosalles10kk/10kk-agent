"""
Real API test runner — makes actual HTTP requests to the platform's own backend
and returns structured evidence for QA tasks.
"""

import time
from dataclasses import dataclass, field

import httpx

BASE = "http://localhost:8000"
TIMEOUT = 10.0


@dataclass
class TestResult:
    method: str
    path: str
    expected_status: int
    status: int = 0
    latency_ms: float = 0.0
    ok: bool = False
    note: str = ""
    response_summary: str = ""


def _call(method: str, path: str, expected: int, json_body=None, label: str = "") -> TestResult:
    result = TestResult(method=method, path=path, expected_status=expected)
    try:
        t0 = time.perf_counter()
        resp = httpx.request(
            method,
            f"{BASE}{path}",
            json=json_body,
            timeout=TIMEOUT,
            headers={"Content-Type": "application/json"} if json_body is not None else {},
        )
        result.latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        result.status = resp.status_code
        result.ok = resp.status_code == expected

        # Summarize response
        try:
            data = resp.json()
            if isinstance(data, list):
                result.response_summary = f"lista com {len(data)} item(ns)"
                if data and isinstance(data[0], dict):
                    keys = list(data[0].keys())[:5]
                    result.response_summary += f" — campos: {', '.join(keys)}"
            elif isinstance(data, dict):
                keys = list(data.keys())[:6]
                result.response_summary = f"{{{', '.join(keys)}}}"
                # Include relevant values for health check
                if "ok" in data:
                    result.response_summary = f"ok={data.get('ok')} app={data.get('app')} env={data.get('environment')}"
            else:
                result.response_summary = str(data)[:120]
        except Exception:
            result.response_summary = resp.text[:120]

        if label:
            result.note = label
    except httpx.TimeoutException:
        result.note = "TIMEOUT"
        result.ok = False
    except Exception as exc:
        result.note = f"ERROR: {exc.__class__.__name__}"
        result.ok = False

    return result


def run_platform_api_tests() -> list[TestResult]:
    """Execute a comprehensive suite of real API tests against the platform backend."""
    results: list[TestResult] = []

    # ── Health & Settings ──────────────────────────────────────────────────────
    results.append(_call("GET", "/health", 200, label="Health check geral"))
    results.append(_call("GET", "/settings", 200, label="Configurações da plataforma"))

    # ── Organization ──────────────────────────────────────────────────────────
    results.append(_call("GET", "/api/organizations", 200, label="Listar organizações"))
    results.append(_call("GET", "/api/organizations/INVALID_ID_000", 404, label="Org inexistente → 404"))

    # ── LLM ───────────────────────────────────────────────────────────────────
    results.append(_call("GET", "/api/settings/llm/models", 200, label="Listar modelos LLM"))
    results.append(_call("GET", "/api/settings/llm/providers", 200, label="Listar providers LLM"))

    # ── Platform AI ───────────────────────────────────────────────────────────
    results.append(_call("GET", "/api/platform/settings", 200, label="Configurações Platform AI"))
    results.append(_call("GET", "/api/platform/chat/messages", 200, label="Histórico de mensagens Platform AI"))

    # ── Pipelines & Tasks ─────────────────────────────────────────────────────
    results.append(_call("GET", "/api/pipelines", 200, label="Listar pipelines"))
    results.append(_call("GET", "/api/pipelines/tasks", 200, label="Listar todas as tasks"))
    results.append(_call("GET", "/api/pipelines/tasks/pending", 200, label="Tasks pendentes"))
    results.append(_call("GET", "/api/pipelines/tasks/board", 200, label="Task Board"))
    results.append(_call("GET", "/api/pipelines/INVALID_RUN_000", 404, label="Pipeline inexistente → 404"))

    # ── Validation (deve retornar 422) ────────────────────────────────────────
    results.append(_call("POST", "/api/pipelines/tasks", 422, json_body={}, label="POST task vazia → 422 (validação)"))
    results.append(_call("POST", "/api/pipelines", 422, json_body={}, label="POST pipeline vazio → 422 (validação)"))

    # ── Projects ──────────────────────────────────────────────────────────────
    results.append(_call("GET", "/api/projects", 200, label="Listar projetos"))
    results.append(_call("GET", "/api/projects/INVALID_PROJECT_000", 404, label="Projeto inexistente → 404"))

    # ── Chat ──────────────────────────────────────────────────────────────────
    results.append(_call("GET", "/api/chats", 200, label="Listar threads de chat"))

    # ── Scheduler ─────────────────────────────────────────────────────────────
    results.append(_call("GET", "/api/scheduler/jobs", 200, label="Listar jobs agendados"))

    # ── RAG ───────────────────────────────────────────────────────────────────
    results.append(_call("GET", "/api/rag/repositories", 200, label="Listar repositórios RAG"))

    # ── MCP ───────────────────────────────────────────────────────────────────
    results.append(_call("GET", "/api/mcp/servers", 200, label="Listar servidores MCP"))

    # ── Observability ─────────────────────────────────────────────────────────
    results.append(_call("GET", "/api/observability/metrics/system", 200, label="Métricas do sistema"))

    # ── Budget ────────────────────────────────────────────────────────────────
    results.append(_call("GET", "/api/budget/allocations", 200, label="Alocações de budget"))
    results.append(_call("GET", "/api/budget/periods", 200, label="Períodos de budget"))

    # ── Browser tests ─────────────────────────────────────────────────────────
    results.append(_call("GET", "/api/browser-tests/plans", 200, label="Planos de teste QA Browser"))
    results.append(_call("GET", "/api/browser-tests/runs", 200, label="Execuções QA Browser"))

    return results


def format_evidence(results: list[TestResult]) -> str:
    """Format test results as a Markdown evidence report."""
    passed = [r for r in results if r.ok]
    failed = [r for r in results if not r.ok]
    total = len(results)
    avg_latency = round(sum(r.latency_ms for r in results if r.latency_ms > 0) / max(len(results), 1), 1)

    lines = [
        "## Evidência de Testes de API — 10KK AI Company OS",
        "",
        "### Sumário Executivo",
        f"- **Total de testes:** {total}",
        f"- **Passou:** {len(passed)} ({round(len(passed)/total*100)}%)",
        f"- **Falhou:** {len(failed)}",
        f"- **Latência média:** {avg_latency}ms",
        f"- **Backend:** `http://localhost:8000`",
        "",
        "### Resultados Detalhados",
        "",
        "| Status | Método | Endpoint | Esperado | Real | Latência | Observação |",
        "|--------|--------|----------|----------|------|----------|------------|",
    ]

    for r in results:
        icon = "✅" if r.ok else "❌"
        lat = f"{r.latency_ms}ms" if r.latency_ms > 0 else "—"
        lines.append(
            f"| {icon} | `{r.method}` | `{r.path}` | {r.expected_status} | {r.status or '—'} | {lat} | {r.note} |"
        )

    if failed:
        lines += [
            "",
            "### Falhas Encontradas",
            "",
        ]
        for r in failed:
            lines.append(f"**`{r.method} {r.path}`**")
            lines.append(f"- Esperado: `{r.expected_status}` | Recebido: `{r.status or 'sem resposta'}`")
            lines.append(f"- Observação: {r.note}")
            if r.response_summary:
                lines.append(f"- Resposta: `{r.response_summary}`")
            lines.append("")

    lines += [
        "",
        "### Respostas dos Endpoints Principais",
        "",
    ]
    key_endpoints = ["/health", "/api/organizations", "/api/pipelines/tasks", "/api/settings/llm/models"]
    for r in results:
        if r.path in key_endpoints and r.response_summary:
            lines.append(f"- **`{r.path}`**: {r.response_summary}")

    return "\n".join(lines)


def is_qa_task(task_type: str, title: str, description: str) -> bool:
    text = f"{task_type} {title} {description}".lower()
    return any(w in text for w in ["test", "qa", "qualidade", "bug", "explorat", "validar", "validação", "verificar", "audit", "browser", "api"])
