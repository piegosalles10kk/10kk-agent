const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export interface Repository {
  id: string;
  name: string;
  repo_type: 'local_folder' | 'git_repo' | 'document_set';
  path: string;
  organization_id: string | null;
  last_indexed_at: string | null;
  created_at: string;
}

export interface RAGDocument {
  id: string;
  filename: string;
  status: 'pending' | 'indexing' | 'completed' | 'failed';
  created_at: string;
}

export interface RAGRetrievalResponse {
  id: string;
  query: string;
  results: Array<{
    text: string;
    score: number;
    metadata?: any;
  }>;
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

export const ragApi = {
  getRepositories: () => request<Repository[]>("/api/rag/repositories"),
  createRepository: (payload: Partial<Repository>) => 
    request<Repository>("/api/rag/repositories", { method: "POST", body: JSON.stringify(payload) }),
  getDocuments: (repoId: string) => request<RAGDocument[]>(`/api/rag/repositories/${repoId}/documents`),
  triggerIndexing: (repoId: string) => request<{message: string}>(`/api/rag/repositories/${repoId}/index`, { method: "POST" }),
  query: (query: string, repoId?: string) => 
    request<RAGRetrievalResponse>("/api/rag/query", { 
      method: "POST", 
      body: JSON.stringify({ query, repository_id: repoId }) 
    }),
};
