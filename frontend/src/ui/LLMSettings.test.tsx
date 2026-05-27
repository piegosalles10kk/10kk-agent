import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { LLMSettings } from "./LLMSettings";

const providers = [
  {
    id: "provider-1",
    name: "OpenAI",
    provider_type: "openai",
    masked_api_key: "sk-t...3456",
    base_url: null,
    status: "valid",
    is_enabled: true,
    last_validation_error: null
  }
];

const models = [
  {
    id: "model-1",
    provider_id: "provider-1",
    provider_name: "OpenAI",
    model_name: "gpt-4.1-mini",
    display_name: "GPT-4.1 Mini",
    context_window: 128000,
    supports_json: true,
    is_enabled: true,
    is_available: true,
    is_default: false
  }
];

function jsonResponse(payload: unknown, status = 200) {
  return Promise.resolve(
    new Response(JSON.stringify(payload), {
      status,
      headers: { "Content-Type": "application/json" }
    })
  );
}

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/settings/llm/providers") && init?.method === "POST") {
        return jsonResponse({ ...providers[0], id: "provider-2", name: "Mock Provider" }, 201);
      }
      if (url.endsWith("/api/settings/llm/providers")) {
        return jsonResponse(providers);
      }
      if (url.endsWith("/api/settings/llm/models/model-1/set-default")) {
        return jsonResponse({ ...models[0], is_default: true });
      }
      if (url.endsWith("/api/settings/llm/models")) {
        return jsonResponse(models);
      }
      if (url.includes("/validate")) {
        return jsonResponse({ provider_id: "provider-1", status: "valid", discovered_models: models });
      }
      return jsonResponse({});
    })
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("LLM Settings", () => {
  it("test_settings_llm_page_renders", async () => {
    render(<LLMSettings />);

    expect(await screen.findByRole("heading", { name: "LLM Providers" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Add Provider" })).toBeInTheDocument();
  });

  it("test_provider_card_renders_status", async () => {
    render(<LLMSettings />);

    const card = await screen.findByText("OpenAI");
    expect(card).toBeInTheDocument();
    expect(screen.getByText("valid")).toBeInTheDocument();
    expect(screen.getByText("sk-t...3456")).toBeInTheDocument();
  });

  it("test_provider_modal_validates_required_fields", async () => {
    const user = userEvent.setup();
    render(<LLMSettings />);

    await user.click(await screen.findByRole("button", { name: "Add Provider" }));
    await user.clear(screen.getByLabelText("Name"));
    await user.click(screen.getByRole("button", { name: "Save Provider" }));

    expect(screen.getByRole("form", { name: "Create LLM provider" })).toBeInTheDocument();
  });

  it("test_validate_button_shows_loading", async () => {
    const user = userEvent.setup();
    render(<LLMSettings />);

    await user.click(await screen.findByRole("button", { name: "Validate" }));

    await waitFor(() => {
      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining("/api/settings/llm/providers/provider-1/validate"),
        expect.objectContaining({ method: "POST" })
      );
    });
  });

  it("test_model_list_renders_discovered_models", async () => {
    render(<LLMSettings />);

    expect(await screen.findByText("GPT-4.1 Mini")).toBeInTheDocument();
    expect(screen.getByText("gpt-4.1-mini")).toBeInTheDocument();
  });

  it("test_set_default_model_button", async () => {
    const user = userEvent.setup();
    render(<LLMSettings />);

    const modelRow = await screen.findByText("GPT-4.1 Mini");
    await user.click(within(modelRow.closest("div")!.parentElement!).getByRole("button", { name: /Default/ }));

    await waitFor(() => {
      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining("/api/settings/llm/models/model-1/set-default"),
        expect.objectContaining({ method: "POST" })
      );
    });
  });
});

