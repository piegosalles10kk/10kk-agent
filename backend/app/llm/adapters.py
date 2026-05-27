from dataclasses import dataclass

import httpx

from app.llm.models import ProviderType


@dataclass(frozen=True)
class DiscoveredModel:
    model_name: str
    display_name: str
    context_window: int | None = None
    supports_json: bool = True


class ProviderValidationError(Exception):
    pass


class GeminiProviderAdapter:
    def validate(self, api_key: str | None, base_url: str | None) -> list[DiscoveredModel]:
        if not api_key:
            raise ProviderValidationError("Gemini API key is required")
        try:
            resp = httpx.get(
                "https://generativelanguage.googleapis.com/v1beta/models",
                params={"key": api_key},
                timeout=15,
            )
        except httpx.RequestError as exc:
            raise ProviderValidationError(f"Network error reaching Gemini API: {exc}")

        if resp.status_code == 400:
            raise ProviderValidationError("Invalid Gemini API key (400 Bad Request)")
        if resp.status_code == 403:
            raise ProviderValidationError("Gemini API key unauthorized (403 Forbidden)")
        if not resp.is_success:
            raise ProviderValidationError(f"Gemini API returned {resp.status_code}: {resp.text[:200]}")

        discovered = []
        for m in resp.json().get("models", []):
            if "generateContent" not in m.get("supportedGenerationMethods", []):
                continue
            name = m["name"].replace("models/", "")
            discovered.append(DiscoveredModel(
                model_name=name,
                display_name=m.get("displayName", name),
                context_window=m.get("inputTokenLimit"),
                supports_json=True,
            ))
        if not discovered:
            raise ProviderValidationError("No generative models found for this Gemini API key")
        return discovered


class OpenAIProviderAdapter:
    _CHAT_PREFIXES = ("gpt-", "o1", "o3", "o4", "chatgpt-")

    def validate(self, api_key: str | None, base_url: str | None) -> list[DiscoveredModel]:
        if not api_key:
            raise ProviderValidationError("OpenAI API key is required")
        base = (base_url or "https://api.openai.com").rstrip("/")
        try:
            resp = httpx.get(
                f"{base}/v1/models",
                headers={"Authorization": f"Bearer {api_key}"},
                timeout=15,
            )
        except httpx.RequestError as exc:
            raise ProviderValidationError(f"Network error reaching OpenAI API: {exc}")

        if resp.status_code == 401:
            raise ProviderValidationError("Invalid OpenAI API key (401 Unauthorized)")
        if not resp.is_success:
            raise ProviderValidationError(f"OpenAI API returned {resp.status_code}: {resp.text[:200]}")

        all_models = resp.json().get("data", [])
        chat_models = [
            m for m in all_models
            if any(m["id"].startswith(p) for p in self._CHAT_PREFIXES)
        ]
        return [
            DiscoveredModel(model_name=m["id"], display_name=m["id"], context_window=None)
            for m in sorted(chat_models, key=lambda x: x["id"])
        ] or [DiscoveredModel("gpt-4o", "GPT-4o", 128000)]


class AnthropicProviderAdapter:
    def validate(self, api_key: str | None, base_url: str | None) -> list[DiscoveredModel]:
        if not api_key:
            raise ProviderValidationError("Anthropic API key is required")
        try:
            resp = httpx.get(
                "https://api.anthropic.com/v1/models",
                headers={
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                },
                timeout=15,
            )
        except httpx.RequestError as exc:
            raise ProviderValidationError(f"Network error reaching Anthropic API: {exc}")

        if resp.status_code == 401:
            raise ProviderValidationError("Invalid Anthropic API key (401 Unauthorized)")
        if not resp.is_success:
            raise ProviderValidationError(f"Anthropic API returned {resp.status_code}: {resp.text[:200]}")

        models = resp.json().get("data", [])
        return [
            DiscoveredModel(
                model_name=m["id"],
                display_name=m.get("display_name", m["id"]),
                context_window=m.get("context_window"),
                supports_json=True,
            )
            for m in models
        ] or [DiscoveredModel("claude-3-5-sonnet-latest", "Claude 3.5 Sonnet", 200000)]


class DeepSeekProviderAdapter:
    def validate(self, api_key: str | None, base_url: str | None) -> list[DiscoveredModel]:
        if not api_key:
            raise ProviderValidationError("DeepSeek API key is required")
        base = (base_url or "https://api.deepseek.com").rstrip("/")
        try:
            resp = httpx.get(
                f"{base}/v1/models",
                headers={"Authorization": f"Bearer {api_key}"},
                timeout=15,
            )
        except httpx.RequestError as exc:
            raise ProviderValidationError(f"Network error reaching DeepSeek API: {exc}")

        if resp.status_code == 401:
            raise ProviderValidationError("Invalid DeepSeek API key (401 Unauthorized)")
        if not resp.is_success:
            raise ProviderValidationError(f"DeepSeek API returned {resp.status_code}: {resp.text[:200]}")

        models = resp.json().get("data", [])
        return [
            DiscoveredModel(model_name=m["id"], display_name=m["id"], context_window=None)
            for m in models
        ] or [DiscoveredModel("deepseek-chat", "DeepSeek Chat", 64000)]


class OllamaProviderAdapter:
    def validate(self, api_key: str | None, base_url: str | None) -> list[DiscoveredModel]:
        if not base_url:
            raise ProviderValidationError(
                "Ollama base URL é obrigatório. "
                "Se Ollama roda no host, use http://host.docker.internal:11434"
            )
        url = base_url.rstrip("/")
        try:
            resp = httpx.get(f"{url}/api/tags", timeout=8)
            resp.raise_for_status()
            models = resp.json().get("models", [])
            discovered = [
                DiscoveredModel(item["name"], item["name"], None, supports_json=True)
                for item in models
                if item.get("name")
            ]
            if not discovered:
                raise ProviderValidationError(
                    "Ollama está acessível mas não tem modelos instalados. "
                    "Execute: ollama pull llama3.2"
                )
            return discovered
        except httpx.TimeoutException:
            raise ProviderValidationError(
                f"Timeout ao conectar em {url}. "
                "Verifique se Ollama está rodando. "
                "Se estiver no host, use http://host.docker.internal:11434"
            )
        except httpx.ConnectError:
            raise ProviderValidationError(
                f"Conexão recusada em {url}. "
                "Verifique se Ollama está rodando com: ollama serve. "
                "Se estiver no host, use http://host.docker.internal:11434"
            )
        except httpx.RequestError as exc:
            raise ProviderValidationError(f"Erro de rede ao conectar em Ollama: {exc}")


class CustomOpenAICompatibleAdapter:
    def validate(self, api_key: str | None, base_url: str | None) -> list[DiscoveredModel]:
        if not base_url:
            raise ProviderValidationError("Base URL is required for custom OpenAI-compatible providers")
        try:
            headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
            resp = httpx.get(f"{base_url.rstrip('/')}/v1/models", headers=headers, timeout=10)
            resp.raise_for_status()
            models = resp.json().get("data", [])
            return [
                DiscoveredModel(m["id"], m.get("id", m["id"]), None)
                for m in models
            ] or [DiscoveredModel("custom-default", "Custom Default", None)]
        except Exception as exc:
            raise ProviderValidationError(f"Custom provider error: {exc}")


def get_provider_adapter(provider_type: ProviderType):
    adapters = {
        ProviderType.openai: OpenAIProviderAdapter(),
        ProviderType.anthropic: AnthropicProviderAdapter(),
        ProviderType.gemini: GeminiProviderAdapter(),
        ProviderType.deepseek: DeepSeekProviderAdapter(),
        ProviderType.ollama: OllamaProviderAdapter(),
        ProviderType.custom_openai: CustomOpenAICompatibleAdapter(),
    }
    return adapters[provider_type]
