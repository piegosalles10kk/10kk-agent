const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export interface FinancialForecast {
  id: string;
  target_period_start: string;
  estimated_tokens: number;
  confidence_score: number;
  growth_factor: number;
  created_at: string;
}

export interface BusinessInsight {
  id: string;
  type: 'efficiency' | 'cost' | 'growth' | 'risk';
  title: string;
  content: string;
  recommended_action: string | null;
  is_dismissed: boolean;
  created_at: string;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init
  });
  if (!response.ok) throw new Error(`Request failed with ${response.status}`);
  return response.json() as Promise<T>;
}

export const biApi = {
  getForecasts: () => request<FinancialForecast[]>("/api/budget/forecasts"),
  getInsights: () => request<BusinessInsight[]>("/api/budget/insights"),
};
