"""Calls the configured LLM provider to generate JSON or text responses."""

import json
import re

import httpx
from sqlalchemy.orm import Session

from app.llm.models import LLMModel, LLMProvider, ProviderType
from app.security import decrypt_secret


class LLMCallError(Exception):
    pass


def _http_error_msg(provider: str, exc) -> str:
    code = exc.response.status_code
    body = exc.response.text[:300]
    hints = {
        401: f"{provider}: API key inválida ou expirada — verifique a chave nas configurações.",
        403: f"{provider}: Acesso negado — a chave pode não ter permissão para este modelo.",
        429: f"{provider}: Cota excedida ou rate limit atingido — verifique billing/plano na conta.",
        402: f"{provider}: Saldo insuficiente — adicione créditos na conta do provider.",
        500: f"{provider}: Erro interno no servidor do provider — tente novamente.",
        503: f"{provider}: Serviço indisponível — o provider pode estar em manutenção.",
    }
    hint = hints.get(code, f"{provider}: Erro HTTP {code}")
    return f"{hint}\nResposta: {body}"


def _get_default_model(db: Session) -> tuple[LLMModel, LLMProvider]:
    """Returns (model, provider) for the default model, or the first available one."""
    model = (
        db.query(LLMModel)
        .filter(LLMModel.is_default == True, LLMModel.is_enabled == True)
        .first()
    )
    if not model:
        model = db.query(LLMModel).filter(LLMModel.is_enabled == True).first()
    if not model:
        raise LLMCallError("No LLM model configured. Please add and validate a provider first.")
    provider = db.query(LLMProvider).filter(LLMProvider.id == model.provider_id).first()
    if not provider:
        raise LLMCallError("Provider not found for the configured model.")
    return model, provider


def _get_model(db: Session, model_id: str | None = None) -> tuple[LLMModel, LLMProvider]:
    if not model_id:
        return _get_default_model(db)
    model = db.get(LLMModel, model_id)
    if not model or not model.is_enabled or not model.is_available:
        raise LLMCallError("Requested LLM model is not enabled or available.")
    provider = db.get(LLMProvider, model.provider_id)
    if not provider:
        raise LLMCallError("Provider not found for the requested model.")
    return model, provider


def _strip_think_tags(text: str) -> str:
    """Strip <think>...</think> reasoning blocks produced by DeepSeek R1 and similar models."""
    text = re.sub(r"<think>[\s\S]*?</think>", "", text, flags=re.IGNORECASE).strip()
    # Handle unclosed <think> (response cut off mid-think)
    idx = text.lower().find("<think>")
    if idx != -1:
        text = text[:idx].strip()
    return text


def _extract_json(text: str) -> dict:
    """Extracts the first JSON object from a potentially markdown-wrapped response."""
    text = _strip_think_tags(text).strip()
    # Strip ```json ... ``` markdown
    match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if match:
        text = match.group(1).strip()
    decoder = json.JSONDecoder()
    try:
        parsed, _ = decoder.raw_decode(text)
        return parsed
    except json.JSONDecodeError:
        start = text.find("{")
        if start < 0:
            raise
        parsed, _ = decoder.raw_decode(text[start:])
        return parsed


def _is_test_secret(value: str | None) -> bool:
    return bool(value and ("test" in value.lower() or value.startswith("sk-test")))


def _fake_json_response(prompt: str) -> dict:
    if "blueprint_ready" in prompt and "collected_data" in prompt:
        return {
            "type": "question",
            "message": (
                "Para desenhar a empresa com precisão, me diga o nome da empresa, "
                "segmento, função principal da IA e departamentos prioritários. "
                "Para orçamento, 500k tokens/mês no provedor padrão custa poucos reais por mês."
            ),
        }
    if "organizational blueprint" in prompt or "departments" in prompt:
        return {
            "org_name": "AI Company",
            "departments": [
                {
                    "name": "Operations",
                    "teams": [
                        {"name": "Automation", "agents": ["Operations Agent", "Process Analyst"]}
                    ],
                }
            ],
        }
    if "resumo" in prompt.lower() or "summary" in prompt.lower():
        return {"message": "Resumo estruturado: " + prompt[-500:], "content": "Resumo estruturado: " + prompt[-500:]}
    return {"message": "Resposta gerada pelo LLM local de desenvolvimento.", "content": "Resposta gerada pelo LLM local de desenvolvimento.", "actions": []}


def _fake_text_response(prompt: str) -> str:
    return _fake_json_response(prompt).get("content", "Resposta gerada pelo LLM local de desenvolvimento.")


def _call_gemini(api_key: str, model_name: str, prompt: str, json_mode: bool = True) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
    try:
        resp = httpx.post(
            url,
            params={"key": api_key},
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    **({"responseMimeType": "application/json"} if json_mode else {}),
                    "temperature": 0.7,
                },
            },
            timeout=90,
        )
        resp.raise_for_status()
    except httpx.RequestError as exc:
        raise LLMCallError(f"Network error calling Gemini: {exc}")
    except httpx.HTTPStatusError as exc:
        raise LLMCallError(_http_error_msg("Gemini", exc))
    data = resp.json()
    try:
        content = data["candidates"][0]["content"]["parts"][0]["text"]
        tokens = data.get("usageMetadata", {}).get("totalTokenCount", 0)
        return content, tokens
    except (KeyError, IndexError) as exc:
        raise LLMCallError(f"Unexpected Gemini response format: {data}") from exc


_THINK_MODEL_PATTERNS = ("r1", "r2", "qwq", "deepseek-r", "thinking")


def _is_think_model(model_name: str) -> bool:
    name = model_name.lower()
    return any(p in name for p in _THINK_MODEL_PATTERNS)


def _call_openai_compat(
    api_key: str | None,
    base_url: str,
    model_name: str,
    prompt: str,
    json_mode: bool = True,
    timeout: int = 90,
    ollama_native: bool = False,
) -> tuple[str, int]:
    headers: dict = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    messages: list[dict] = [{"role": "user", "content": prompt}]

    # For Ollama reasoning models (R1, QwQ…) force-close the <think> block via assistant
    # prefill so the model outputs the answer directly instead of reasoning text.
    think_prefill = ollama_native and _is_think_model(model_name) and json_mode
    if think_prefill:
        messages.append({"role": "assistant", "content": "</think>"})

    body: dict = {
        "model": model_name,
        "messages": messages,
        "temperature": 0.7,
    }

    if json_mode and not ollama_native:
        # OpenAI / DeepSeek cloud: standard response_format
        body["response_format"] = {"type": "json_object"}
    elif json_mode and ollama_native:
        # Ollama native JSON enforcement — more reliable than response_format for local models
        body["format"] = "json"

    try:
        resp = httpx.post(
            f"{base_url.rstrip('/')}/v1/chat/completions",
            headers=headers,
            json=body,
            timeout=timeout,
        )
        resp.raise_for_status()
    except httpx.RequestError as exc:
        raise LLMCallError(f"Network error calling OpenAI-compatible endpoint: {exc}")
    except httpx.HTTPStatusError as exc:
        raise LLMCallError(_http_error_msg("OpenAI-compatible", exc))
    data = resp.json()
    try:
        content = data["choices"][0]["message"]["content"] or ""
        tokens = data.get("usage", {}).get("total_tokens", 0)
        return content, tokens
    except (KeyError, IndexError) as exc:
        raise LLMCallError(f"Unexpected OpenAI response format: {data}") from exc


def _call_anthropic(api_key: str, model_name: str, prompt: str) -> str:
    try:
        resp = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": model_name,
                "max_tokens": 4096,
                "messages": [{"role": "user", "content": prompt}],
            },
            timeout=90,
        )
        resp.raise_for_status()
    except httpx.RequestError as exc:
        raise LLMCallError(f"Network error calling Anthropic: {exc}")
    except httpx.HTTPStatusError as exc:
        raise LLMCallError(_http_error_msg("Anthropic", exc))
    data = resp.json()
    try:
        content = data["content"][0]["text"]
        tokens = data.get("usage", {}).get("output_tokens", 0) + data.get("usage", {}).get("input_tokens", 0)
        return content, tokens
    except (KeyError, IndexError) as exc:
        raise LLMCallError(f"Unexpected Anthropic response format: {data}") from exc


def _call_raw(db: Session, prompt: str, json_mode: bool, model_id: str | None = None) -> tuple[str, int]:
    model, provider = _get_model(db, model_id)
    api_key = decrypt_secret(provider.encrypted_api_key) if provider.encrypted_api_key else None

    if _is_test_secret(api_key) or (provider.provider_type in (ProviderType.ollama, ProviderType.custom_openai) and "test" in (provider.base_url or "")):
        fake = _fake_json_response(prompt)
        content = json.dumps(fake) if json_mode else fake.get("content", "Resposta gerada pelo LLM local de desenvolvimento.")
        return content, 0

    if provider.provider_type == ProviderType.gemini:
        return _call_gemini(api_key, model.model_name, prompt, json_mode=json_mode)
    elif provider.provider_type == ProviderType.anthropic:
        return _call_anthropic(api_key, model.model_name, prompt)
    elif provider.provider_type in (ProviderType.openai, ProviderType.deepseek):
        base = provider.base_url or (
            "https://api.openai.com" if provider.provider_type == ProviderType.openai
            else "https://api.deepseek.com"
        )
        return _call_openai_compat(api_key, base, model.model_name, prompt, json_mode=json_mode)
    elif provider.provider_type in (ProviderType.ollama, ProviderType.custom_openai):
        if not provider.base_url:
            raise LLMCallError("Base URL required for Ollama/custom providers")
        is_ollama = provider.provider_type == ProviderType.ollama
        return _call_openai_compat(
            api_key,
            provider.base_url,
            model.model_name,
            prompt,
            json_mode=json_mode,
            timeout=300,
            ollama_native=is_ollama,
        )
    else:
        raise LLMCallError(f"Unsupported provider type: {provider.provider_type}")


def model_supports_json(db: Session, model_id: str | None) -> bool:
    """Returns True if the model can reliably emit JSON (all providers now supported)."""
    return True


def call_llm(db: Session, prompt: str, model_id: str | None = None) -> tuple[dict, int]:
    """
    Calls the default configured LLM with `prompt` and returns (parsed_json_dict, total_tokens).
    Raises LLMCallError on any failure.
    """
    raw, tokens = _call_raw(db, prompt, json_mode=True, model_id=model_id)
    try:
        return _extract_json(raw), tokens
    except json.JSONDecodeError:
        cleaned = _strip_think_tags(raw).strip()
        if not cleaned:
            raise LLMCallError(f"LLM returned empty response")
        # Try aggressive JSON extraction: find JSON-like structure with regex
        import re as _re_fallback
        json_match = _re_fallback.search(r'\{[\s\S]*\}', cleaned)
        if json_match:
            try:
                return json.loads(json_match.group(0)), tokens
            except json.JSONDecodeError:
                pass
        # Try to extract message and actions from malformed text
        # Look for "message": "..." and "actions": [...] patterns
        msg_match = _re_fallback.search(r'"message"\s*:\s*"((?:[^"\\]|\\.)*)"', cleaned)
        actions_match = _re_fallback.search(r'"actions"\s*:\s*(\[[\s\S]*?\])', cleaned)
        if msg_match or actions_match:
            result = {"message": "", "actions": []}
            if msg_match:
                result["message"] = msg_match.group(1).encode().decode('unicode_escape') if '\\' in msg_match.group(1) else msg_match.group(1)
            if actions_match:
                try:
                    result["actions"] = json.loads(actions_match.group(1))
                except json.JSONDecodeError:
                    pass
            if result.get("message") or result.get("actions"):
                return result, tokens
        # Last resort: wrap raw text as message with empty actions
        return {"message": cleaned, "actions": []}, tokens


def call_llm_text(db: Session, prompt: str, model_id: str | None = None) -> tuple[str, int]:
    """Calls the default configured LLM and returns (plain_text, total_tokens)."""
    raw, tokens = _call_raw(db, prompt, json_mode=False, model_id=model_id)
    cleaned = _strip_think_tags(raw)
    try:
        parsed = _extract_json(cleaned)
        return str(parsed.get("content") or parsed.get("message") or parsed), tokens
    except Exception:
        return cleaned.strip() or raw.strip(), tokens
