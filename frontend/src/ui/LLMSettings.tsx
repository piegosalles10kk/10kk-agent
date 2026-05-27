import { Check, Cloud, KeyRound, Loader2, Plus, RefreshCw, Star } from "lucide-react";
import { FormEvent, useEffect, useMemo, useState } from "react";

import {
  createProvider,
  listModels,
  listProviders,
  setDefaultModel,
  syncModels,
  updateModel,
  validateProvider,
  type LLMModel,
  type LLMProvider,
  type ProviderType
} from "../services/llmSettings";

const providerTypes: Array<{ value: ProviderType; label: string }> = [
  { value: "openai", label: "OpenAI" },
  { value: "anthropic", label: "Claude / Anthropic" },
  { value: "gemini", label: "Gemini" },
  { value: "deepseek", label: "DeepSeek" },
  { value: "ollama", label: "Local / Ollama" },
  { value: "custom_openai", label: "Custom OpenAI-Compatible" }
];

const statusClass: Record<LLMProvider["status"], string> = {
  valid: "bg-emerald-50 text-emerald-700",
  invalid: "bg-red-50 text-red-700",
  disabled: "bg-slate-100 text-slate-600",
  unvalidated: "bg-amber-50 text-amber-700"
};

export function LLMSettings() {
  const [providers, setProviders] = useState<LLMProvider[]>([]);
  const [models, setModels] = useState<LLMModel[]>([]);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [providerType, setProviderType] = useState<ProviderType>("openai");
  const [name, setName] = useState("OpenAI");
  const [apiKey, setApiKey] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [loadingAction, setLoadingAction] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const modelsByProvider = useMemo(() => {
    return models.reduce<Record<string, LLMModel[]>>((acc, model) => {
      acc[model.provider_id] = [...(acc[model.provider_id] ?? []), model];
      return acc;
    }, {});
  }, [models]);

  async function refresh() {
    const [nextProviders, nextModels] = await Promise.all([listProviders(), listModels()]);
    setProviders(nextProviders);
    setModels(nextModels);
  }

  useEffect(() => {
    refresh().catch(() => setError("Could not load LLM settings"));
  }, []);

  function onProviderTypeChange(nextType: ProviderType) {
    setProviderType(nextType);
    setName(providerTypes.find((type) => type.value === nextType)?.label ?? nextType);
  }

  async function onCreateProvider(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setLoadingAction("create");
    try {
      await createProvider({
        name,
        provider_type: providerType,
        api_key: apiKey || undefined,
        base_url: baseUrl || undefined
      });
      setIsModalOpen(false);
      setApiKey("");
      setBaseUrl("");
      await refresh();
    } catch {
      setError("Provider fields are invalid");
    } finally {
      setLoadingAction(null);
    }
  }

  async function runProviderAction(providerId: string, action: "validate" | "sync") {
    setError(null);
    setLoadingAction(`${action}:${providerId}`);
    try {
      if (action === "validate") {
        await validateProvider(providerId);
      } else {
        await syncModels(providerId);
      }
      await refresh();
    } catch {
      setError(action === "validate" ? "Provider validation failed" : "Model sync failed");
    } finally {
      setLoadingAction(null);
    }
  }

  async function onSetDefault(modelId: string) {
    setLoadingAction(`default:${modelId}`);
    await setDefaultModel(modelId);
    await refresh();
    setLoadingAction(null);
  }

  async function onToggleModel(model: LLMModel) {
    setLoadingAction(`toggle:${model.id}`);
    await updateModel(model.id, { is_enabled: !model.is_enabled });
    await refresh();
    setLoadingAction(null);
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between gap-4">
        <div>
          <h3 className="text-lg font-semibold">LLM Providers</h3>
          <p className="mt-1 text-sm text-slate-600">
            Configure cloud and local model providers used by agents and workflows.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setIsModalOpen(true)}
          className="flex h-10 items-center gap-2 rounded-md bg-ink px-3 text-sm font-semibold text-white"
        >
          <Plus className="h-4 w-4" />
          Add Provider
        </button>
      </div>

      {error ? (
        <div role="alert" className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      ) : null}

      <div className="grid grid-cols-2 gap-4">
        {providers.map((provider) => {
          const providerModels = modelsByProvider[provider.id] ?? [];
          return (
            <article key={provider.id} className="rounded-md border border-line bg-white p-5">
              <div className="flex items-start justify-between gap-4">
                <div className="flex items-start gap-3">
                  <div className="rounded-md bg-panel p-2">
                    <Cloud className="h-5 w-5 text-signal" />
                  </div>
                  <div>
                    <h4 className="font-semibold">{provider.name}</h4>
                    <p className="mt-1 text-xs uppercase text-slate-500">{provider.provider_type}</p>
                  </div>
                </div>
                <span className={`rounded px-2 py-1 text-xs font-semibold ${statusClass[provider.status]}`}>
                  {provider.status}
                </span>
              </div>

              <div className="mt-4 grid gap-2 text-sm text-slate-600">
                <div className="flex items-center gap-2">
                  <KeyRound className="h-4 w-4" />
                  <span>{provider.masked_api_key ?? "No API key"}</span>
                </div>
                {provider.base_url ? <p className="truncate">Base URL: {provider.base_url}</p> : null}
              </div>

              <div className="mt-4 flex gap-2">
                <button
                  type="button"
                  onClick={() => runProviderAction(provider.id, "validate")}
                  className="flex h-9 items-center gap-2 rounded-md border border-line px-3 text-sm font-semibold"
                >
                  {loadingAction === `validate:${provider.id}` ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Check className="h-4 w-4" />
                  )}
                  Validate
                </button>
                <button
                  type="button"
                  onClick={() => runProviderAction(provider.id, "sync")}
                  className="flex h-9 items-center gap-2 rounded-md border border-line px-3 text-sm font-semibold"
                >
                  <RefreshCw className="h-4 w-4" />
                  Sync Models
                </button>
              </div>

              <div className="mt-5 border-t border-line pt-4">
                <h5 className="text-sm font-semibold">Discovered Models</h5>
                <div className="mt-3 space-y-2">
                  {providerModels.length === 0 ? (
                    <p className="text-sm text-slate-500">No models discovered yet.</p>
                  ) : (
                    providerModels.map((model) => (
                      <div
                        key={model.id}
                        className="flex items-center justify-between gap-3 rounded-md bg-panel px-3 py-2"
                      >
                        <div>
                          <p className="text-sm font-semibold">{model.display_name}</p>
                          <p className="text-xs text-slate-500">{model.model_name}</p>
                        </div>
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => onToggleModel(model)}
                            className="rounded border border-line px-2 py-1 text-xs font-semibold"
                          >
                            {model.is_enabled ? "Enabled" : "Disabled"}
                          </button>
                          <button
                            type="button"
                            onClick={() => onSetDefault(model.id)}
                            className={[
                              "rounded px-2 py-1 text-xs font-semibold",
                              model.is_default ? "bg-signal text-white" : "border border-line"
                            ].join(" ")}
                          >
                            <Star className="inline h-3 w-3" /> Default
                          </button>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </article>
          );
        })}
      </div>

      {providers.length === 0 ? (
        <div className="rounded-md border border-dashed border-line bg-white p-8 text-center text-sm text-slate-600">
          No LLM providers configured.
        </div>
      ) : null}

      {isModalOpen ? (
        <div className="fixed inset-0 z-10 grid place-items-center bg-black/30 p-4">
          <form
            aria-label="Create LLM provider"
            onSubmit={onCreateProvider}
            className="w-full max-w-lg rounded-md bg-white p-5 shadow-xl"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-semibold">Add LLM Provider</h3>
              <button type="button" onClick={() => setIsModalOpen(false)} className="text-sm font-semibold">
                Close
              </button>
            </div>

            <div className="mt-5 grid gap-4">
              <label className="grid gap-1 text-sm font-medium">
                Provider type
                <select
                  value={providerType}
                  onChange={(event) => onProviderTypeChange(event.target.value as ProviderType)}
                  className="h-10 rounded-md border border-line px-3"
                >
                  {providerTypes.map((type) => (
                    <option key={type.value} value={type.value}>
                      {type.label}
                    </option>
                  ))}
                </select>
              </label>
              <label className="grid gap-1 text-sm font-medium">
                Name
                <input
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                  className="h-10 rounded-md border border-line px-3"
                  required
                />
              </label>
              <label className="grid gap-1 text-sm font-medium">
                API key
                <input
                  value={apiKey}
                  onChange={(event) => setApiKey(event.target.value)}
                  className="h-10 rounded-md border border-line px-3"
                  type="password"
                />
              </label>
              <label className="grid gap-1 text-sm font-medium">
                Base URL
                <input
                  value={baseUrl}
                  onChange={(event) => setBaseUrl(event.target.value)}
                  className="h-10 rounded-md border border-line px-3"
                  placeholder="http://localhost:11434"
                />
              </label>
            </div>

            <div className="mt-5 flex justify-end">
              <button
                type="submit"
                className="flex h-10 items-center gap-2 rounded-md bg-ink px-4 text-sm font-semibold text-white"
              >
                {loadingAction === "create" ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                Save Provider
              </button>
            </div>
          </form>
        </div>
      ) : null}
    </div>
  );
}

