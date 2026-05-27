"""
Real frontend browser test runner — uses Playwright (headless Chromium) to
navigate the React SPA, click each sidebar module, capture JS console errors,
and measure load times. Returns structured evidence for QA tasks.
"""

import time
from dataclasses import dataclass, field
from typing import Optional

FRONTEND_URL = "http://frontend:5173"

# All 22 sidebar modules — (data-module id, label in sidebar)
# Labels must match App.tsx exactly so the data-module selector is used first,
# with the label as a reliable fallback.
MODULES = [
    ("command-center",  "Command Center"),
    ("platform-ai",     "Platform AI"),
    ("pipeline",        "Pipelines"),
    ("task-board",      "Task Board"),
    ("projects",        "Projects"),
    ("organization",    "Organization"),
    ("canvas",          "Agent Canvas"),
    ("coding",          "Coding & AI Dev"),
    ("rag",             "Knowledge Base"),
    ("mcp",             "MCP & Patches"),
    ("qa-browser",      "QA Browser"),
    ("remote-ops",      "RemoteOps"),
    ("cyber",           "Cyber Security"),
    ("hiring",          "Hiring & Talents"),
    ("governance",      "Governance & Audit"),
    ("bi",              "Business Intelligence"),
    ("teams-chats",     "Teams & Chats"),
    ("itil",            "ITIL"),
    ("scheduler",       "Scheduler"),
    ("budget",          "Budget"),
    ("human-approval",  "Human Approval"),
    ("settings",        "Settings"),
]


@dataclass
class ModuleResult:
    module_id: str
    module_label: str
    loaded: bool = False
    load_ms: float = 0.0
    console_errors: list[str] = field(default_factory=list)
    dom_errors: list[str] = field(default_factory=list)
    note: str = ""


def run_frontend_tests(frontend_url: str = FRONTEND_URL) -> list[ModuleResult]:
    """Navigate the SPA and test each sidebar module with a real browser."""
    from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

    results: list[ModuleResult] = []

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
        page = browser.new_page()

        # Collect all JS console errors globally
        _all_errors: list[str] = []
        page.on("console", lambda msg: _all_errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda exc: _all_errors.append(f"PageError: {exc}"))

        # Initial load
        try:
            page.goto(frontend_url, timeout=20_000, wait_until="networkidle")
        except Exception as exc:
            results.append(ModuleResult(
                module_id="__init__",
                module_label="Initial Load",
                loaded=False,
                note=f"Failed to load app: {exc}",
            ))
            browser.close()
            return results

        for module_id, module_label in MODULES:
            errors_before = len(_all_errors)
            result = ModuleResult(module_id=module_id, module_label=module_label)

            try:
                # Try clicking via data-module attribute first, then text fallback
                t0 = time.perf_counter()
                selector = f"[data-module='{module_id}']"
                try:
                    page.click(selector, timeout=4_000)
                except PWTimeout:
                    # Try clicking by text content as fallback
                    page.get_by_text(module_label, exact=False).first.click(timeout=4_000)

                # Wait for the main content area to settle
                try:
                    page.wait_for_load_state("networkidle", timeout=6_000)
                except PWTimeout:
                    pass  # networkidle timeout is acceptable — page may still be functional

                result.load_ms = round((time.perf_counter() - t0) * 1000, 1)
                result.loaded = True

                # Capture console errors that appeared during this navigation
                new_errors = _all_errors[errors_before:]
                result.console_errors = [e for e in new_errors if _is_real_error(e)]

                # Check DOM for visible error states
                result.dom_errors = _scan_dom_errors(page)

            except Exception as exc:
                result.loaded = False
                result.note = str(exc)[:200]

            results.append(result)

        browser.close()

    return results


def _is_real_error(msg: str) -> bool:
    """Filter out noise — React DevTools, favicon 404s, etc."""
    noise = [
        "favicon",
        "Download the React DevTools",
        "ReactDOM.render",
        "Warning:",
        "chunk-",
        "hot-update",
    ]
    return not any(n.lower() in msg.lower() for n in noise)


def _scan_dom_errors(page) -> list[str]:
    """Scan only explicit error UI elements — avoids false positives from content areas.

    The frontend marks real error banners with data-error-banner. We also check
    [role='alert'] as a semantic fallback. Text-based selectors are intentionally
    avoided because task outputs and chat history contain user-generated content
    (e.g. QA reports) that would produce false positives.
    """
    found = []
    try:
        for sel in ["[data-error-banner]", "[role='alert']"]:
            try:
                els = page.locator(sel).all()
                for el in els:
                    if el.is_visible(timeout=300):
                        text = el.inner_text(timeout=300).strip()[:120]
                        if text and text not in found:
                            found.append(text)
            except Exception:
                pass
    except Exception:
        pass
    return found[:5]


def format_browser_evidence(results: list[ModuleResult]) -> str:
    """Format browser test results as Markdown evidence."""
    loaded = [r for r in results if r.loaded]
    failed = [r for r in results if not r.loaded]
    with_errors = [r for r in loaded if r.console_errors or r.dom_errors]
    clean = [r for r in loaded if not r.console_errors and not r.dom_errors]
    total = len(results)
    avg_load = round(sum(r.load_ms for r in loaded) / max(len(loaded), 1), 1)

    lines = [
        "## Evidência de Testes de Browser (Playwright) — 10KK AI Company OS",
        "",
        "### Sumário Executivo",
        f"- **Total de módulos testados:** {total}",
        f"- **Carregou sem erros:** {len(clean)} ({round(len(clean)/total*100)}%)",
        f"- **Carregou com alertas:** {len(with_errors)}",
        f"- **Falhou ao carregar:** {len(failed)}",
        f"- **Tempo médio de carregamento:** {avg_load}ms",
        f"- **Frontend:** `{FRONTEND_URL}`",
        "",
        "### Resultados por Módulo",
        "",
        "| Status | Módulo | ID | Load (ms) | Erros JS | Erros DOM |",
        "|--------|--------|----|-----------|----------|-----------|",
    ]

    for r in results:
        if not r.loaded:
            icon = "❌"
            load = "—"
            js_err = "—"
            dom_err = "—"
        elif r.console_errors or r.dom_errors:
            icon = "⚠️"
            load = f"{r.load_ms}ms"
            js_err = str(len(r.console_errors))
            dom_err = str(len(r.dom_errors))
        else:
            icon = "✅"
            load = f"{r.load_ms}ms"
            js_err = "0"
            dom_err = "0"

        lines.append(f"| {icon} | {r.module_label} | `{r.module_id}` | {load} | {js_err} | {dom_err} |")

    if failed:
        lines += ["", "### Módulos que Falharam ao Carregar", ""]
        for r in failed:
            lines.append(f"**{r.module_label}** (`{r.module_id}`)")
            lines.append(f"- Motivo: {r.note or 'Timeout / elemento não encontrado'}")
            lines.append("")

    if with_errors:
        lines += ["", "### Módulos com Erros Detectados", ""]
        for r in with_errors:
            lines.append(f"**{r.module_label}** (`{r.module_id}`) — load: {r.load_ms}ms")
            for e in r.console_errors:
                lines.append(f"- [JS] `{e[:200]}`")
            for e in r.dom_errors:
                lines.append(f"- [DOM] {e}")
            lines.append("")

    if clean:
        lines += ["", "### Módulos OK", ""]
        for r in clean:
            lines.append(f"- ✅ **{r.module_label}** — {r.load_ms}ms")

    return "\n".join(lines)
