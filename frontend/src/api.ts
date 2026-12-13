import type { JobDetail, JobSummary, Resume } from "./types";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, init);
  } catch {
    throw new ApiError(0, "Cannot reach the server. Is the backend running?");
  }
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") message = body.detail;
    } catch {
      /* not JSON */
    }
    throw new ApiError(res.status, message);
  }
  const type = res.headers.get("content-type") ?? "";
  return (type.includes("application/json") ? res.json() : res.text()) as Promise<T>;
}

function form(input: { file?: File | null; text?: string }): FormData {
  const data = new FormData();
  if (input.file) data.append("file", input.file);
  else if (input.text) data.append("text", input.text);
  return data;
}

export const api = {
  health: () => request<{ status: string; model: string; llm_configured: boolean }>("/api/health"),
  getResume: () => request<Resume>("/api/resume"),
  uploadResume: (input: { file?: File | null; text?: string }) =>
    request<Resume>("/api/resume", { method: "POST", body: form(input) }),
  listJobs: () => request<JobSummary[]>("/api/jobs"),
  getJob: (id: string) => request<JobDetail>(`/api/jobs/${id}`),
  addJob: (input: { file?: File | null; text?: string }) =>
    request<JobDetail>("/api/jobs", { method: "POST", body: form(input) }),
  reanalyseJob: (id: string) => request<JobDetail>(`/api/jobs/${id}/analyse`, { method: "POST" }),
  deleteJob: (id: string) => request<{ deleted: string }>(`/api/jobs/${id}`, { method: "DELETE" }),
  jobRaw: (id: string) => request<string>(`/api/jobs/${id}/raw`),
  index: () => request<string>("/api/index"),
  chat: (message: string, chatId: string | null) =>
    request<{
      chat_id: string;
      reply: string;
      intent: string;
      jobs_used: { id: string; number: number; title: string }[];
    }>("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, chat_id: chatId }),
    }),
};
