const BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export type PipelineStatus = "pending" | "running" | "waiting_human" | "waiting_agent" | "completed" | "failed";
export type TaskStatus = "unassigned" | "pending" | "assigned" | "claimed" | "analyzing" | "in_progress" | "review" | "done" | "completed" | "failed";

export interface EvidenceEntry {
  step: string;
  author?: string;
  author_type?: string;
  content: string;
  timestamp: string;
}

export interface PipelineTask {
  id: string;
  stage_id: string | null;
  run_id: string | null;
  title: string;
  description: string | null;
  task_type: string;
  task_origin: string | null;
  assigned_team_id: string | null;
  assigned_agent_id: string | null;
  human_assignee: string | null;
  status: TaskStatus;
  output: string | null;
  error: string | null;
  itil_incident_id?: string | null;
  priority?: string | null;
  severity?: string | null;
  source?: string | null;
  requester_name?: string | null;
  evidence_log?: EvidenceEntry[] | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface TaskBoardItem extends PipelineTask {
  run_title: string;
  stage_type: string;
  stage_label: string;
}

export interface PipelineStage {
  id: string;
  run_id: string;
  stage_type: string;
  status: string;
  assigned_team_id: string | null;
  session_id: string | null;
  result_summary: string | null;
  human_approval_required: string;
  created_at: string;
  completed_at: string | null;
  tasks: PipelineTask[];
}

export interface PipelineRun {
  id: string;
  title: string;
  description: string;
  pipeline_type: string;
  current_stage: string | null;
  status: PipelineStatus;
  accumulated_context: string | null;
  organization_id: string | null;
  created_at: string;
  updated_at: string;
  stages: PipelineStage[];
}

export const STAGE_LABELS: Record<string, string> = {
  architecture: "Arquitetura",
  arch_review: "Review Arq.",
  sprint_planning: "Sprint Planning",
  development: "Desenvolvimento",
  code_review: "Code Review",
  qa: "QA",
  devops: "DevOps",
  itil_fix: "ITIL Fix",
};

export const STAGE_TEAM_TYPE: Record<string, string> = {
  architecture: "architecture",
  arch_review: "architecture",
  sprint_planning: "product",
  development: "development",
  code_review: "development",
  qa: "qa",
  devops: "operations",
  itil_fix: "operations",
};

export const pipelineApi = {
  list: async (): Promise<PipelineRun[]> => {
    const res = await fetch(`${BASE}/api/pipelines`);
    if (!res.ok) throw new Error("Failed to load pipelines");
    return res.json();
  },

  get: async (id: string): Promise<PipelineRun> => {
    const res = await fetch(`${BASE}/api/pipelines/${id}`);
    if (!res.ok) throw new Error("Pipeline not found");
    return res.json();
  },

  start: async (id: string): Promise<PipelineRun> => {
    const res = await fetch(`${BASE}/api/pipelines/${id}/start`, { method: "POST" });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },

  advance: async (id: string, resultSummary: string, approved: boolean): Promise<PipelineRun> => {
    const res = await fetch(`${BASE}/api/pipelines/${id}/advance`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ result_summary: resultSummary, approved }),
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },

  stages: async (id: string): Promise<PipelineStage[]> => {
    const res = await fetch(`${BASE}/api/pipelines/${id}/stages`);
    if (!res.ok) throw new Error("Failed to load stages");
    return res.json();
  },

  pendingTasks: async (teamId?: string, agentId?: string): Promise<PipelineTask[]> => {
    const params = new URLSearchParams();
    if (teamId) params.set("team_id", teamId);
    if (agentId) params.set("agent_id", agentId);
    const res = await fetch(`${BASE}/api/pipelines/tasks/pending?${params}`);
    if (!res.ok) throw new Error("Failed to load tasks");
    return res.json();
  },

  claimTask: async (taskId: string, agentId?: string, humanAssignee?: string): Promise<PipelineTask> => {
    const res = await fetch(`${BASE}/api/pipelines/tasks/${taskId}/claim`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ agent_id: agentId ?? null, human_assignee: humanAssignee ?? null }),
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },

  completeTask: async (taskId: string, output: string, success: boolean): Promise<PipelineTask> => {
    const res = await fetch(`${BASE}/api/pipelines/tasks/${taskId}/complete`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ output, success }),
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },

  updateTaskStatus: async (taskId: string, status: string, output?: string): Promise<PipelineTask> => {
    const res = await fetch(`${BASE}/api/pipelines/tasks/${taskId}/status`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status, output: output ?? null }),
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },

  generateTasks: async (runId: string): Promise<{ id: string; title: string; task_type: string }[]> => {
    const res = await fetch(`${BASE}/api/pipelines/${runId}/generate-tasks`, { method: "POST" });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },

  boardTasks: async (runId?: string, teamId?: string, humanAssignee?: string): Promise<TaskBoardItem[]> => {
    const params = new URLSearchParams();
    if (runId) params.set("run_id", runId);
    if (teamId) params.set("team_id", teamId);
    if (humanAssignee) params.set("human_assignee", humanAssignee);
    const res = await fetch(`${BASE}/api/pipelines/tasks/board?${params}`);
    if (!res.ok) throw new Error("Failed to load board tasks");
    return res.json();
  },

  allTasks: async (origin?: string, status?: string): Promise<TaskBoardItem[]> => {
    const params = new URLSearchParams();
    if (origin) params.set("origin", origin);
    if (status) params.set("status", status);
    const res = await fetch(`${BASE}/api/pipelines/tasks?${params}`);
    if (!res.ok) throw new Error("Failed to load all tasks");
    return res.json();
  },

  createStandaloneTask: async (data: {
    title: string;
    description?: string;
    task_type?: string;
    task_origin?: string;
    assigned_agent_id?: string;
    assigned_team_id?: string;
    auto_execute?: boolean;
  }): Promise<PipelineTask> => {
    const res = await fetch(`${BASE}/api/pipelines/tasks`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },

  executeTask: async (taskId: string): Promise<PipelineTask> => {
    const res = await fetch(`${BASE}/api/pipelines/tasks/${taskId}/execute`, { method: "POST" });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },
};
