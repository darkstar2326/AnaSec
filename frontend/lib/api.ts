export type JobStatus =
  | "queued"
  | "running_worker"
  | "thinking"
  | "validating"
  | "applying"
  | "done"
  | "failed"
  | "stopped";

export const TERMINAL_STATUSES: JobStatus[] = ["done", "failed", "stopped"];

export interface Payload {
  label: string;
  language: string;
  code: string;
}

export interface Job {
  id: string;
  kind: "ctf" | "repo_audit" | "code_edit";
  status: JobStatus;
  created_at: string;
  input: Record<string, unknown>;
  worker_output?: string | null;
  think_tank_brief?: string | null;
  validator_output?: string | null;
  writeup_md?: string | null;
  payloads: Payload[];
  chat_history: { role: string; content: string }[];
  pr_url?: string | null;
  error?: string | null;
}

export interface GatewayUsage {
  tokens: number;
  source: "account_total" | "tracked_by_ana";
  requests?: number;
  month?: string;
  resets_at?: string;
}

export interface Usage {
  used: number;
  budget: number;
  freellmapi: GatewayUsage | null;
  omniroute: GatewayUsage;
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...init,
    credentials: "include",
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`${res.status}: ${body}`);
  }
  return res.json();
}

export const api = {
  login: (username: string, password: string) =>
    req<{ ok: boolean; token: string }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),
  logout: () => req("/api/auth/logout", { method: "POST" }),

  submitCTF: (payload: Record<string, unknown>) =>
    req<{ job_id: string }>("/api/jobs/ctf", { method: "POST", body: JSON.stringify(payload) }),

  submitRepo: (repo_url: string, notes: string, disclose_responsibly: boolean) =>
    req<{ job_id: string }>("/api/jobs/repo", {
      method: "POST",
      body: JSON.stringify({ repo_url, notes, disclose_responsibly }),
    }),

  submitCodeEdit: (repo_url: string, base_branch: string, task_description: string, owner_confirmed: boolean) =>
    req<{ job_id: string }>("/api/jobs/code-edit", {
      method: "POST",
      body: JSON.stringify({ repo_url, base_branch, task_description, owner_confirmed }),
    }),

  getJob: (jobId: string) => req<Job>(`/api/jobs/${jobId}`),
  listJobs: () => req<Job[]>("/api/jobs"),
  stopJob: (jobId: string) => req<{ ok: boolean }>(`/api/jobs/${jobId}/stop`, { method: "POST" }),

  chat: (jobId: string, message: string) =>
    req<{ reply: string }>("/api/chat", {
      method: "POST",
      body: JSON.stringify({ job_id: jobId, message }),
    }),

  getUsage: () => req<Usage>("/api/usage"),
};
