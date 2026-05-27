const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export interface ScheduledJob {
  id: string;
  name: string;
  description: string | null;
  cron_expression: string | null;
  interval_seconds: number | null;
  graph_version_id: string | null;
  agent_id: string | null;
  status: 'active' | 'paused' | 'completed' | 'failed';
  next_run_at: string | null;
  last_run_at: string | null;
  created_at: string;
}

export interface JobExecution {
  id: string;
  job_id: string;
  status: 'pending' | 'running' | 'success' | 'failed';
  started_at: string | null;
  finished_at: string | null;
  result: string | null;
  error: string | null;
}

export interface SchedulerDashboard {
  total_jobs: number;
  active_jobs: number;
  executions_today: number;
  failed_executions_today: number;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init
  });
  if (!response.ok) throw new Error(`Request failed with ${response.status}`);
  return response.json() as Promise<T>;
}

export const schedulerApi = {
  getDashboard: () => request<SchedulerDashboard>("/api/scheduler/dashboard"),
  getJobs: () => request<ScheduledJob[]>("/api/scheduler/jobs"),
  createJob: (payload: Partial<ScheduledJob>) => 
    request<ScheduledJob>("/api/scheduler/jobs", { method: "POST", body: JSON.stringify(payload) }),
  getExecutions: (jobId?: string) => {
    const path = jobId ? `/api/scheduler/executions?job_id=${jobId}` : "/api/scheduler/executions";
    return request<JobExecution[]>(path);
  },
  triggerJob: (id: string) => request<JobExecution>(`/api/scheduler/jobs/${id}/trigger`, { method: "POST" }),
};
