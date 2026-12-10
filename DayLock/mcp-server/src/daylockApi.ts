// Thin client for the DayLock REST API (the Python backend).
// All business rules (day lock, allowed titles) live in the backend. This file only forwards calls.

const BASE_URL = process.env.DAYLOCK_API_URL ?? "http://localhost:8000";

export const TASK_TITLES = ["Gym", "Communication", "AI", "Cloud/DevOps", "SAP BTP"] as const;
export const TASK_STATUSES = ["pending", "in_progress", "done"] as const;

export type TaskTitle = (typeof TASK_TITLES)[number];
export type TaskStatus = (typeof TASK_STATUSES)[number];

export interface Task {
  id: number;
  title: TaskTitle;
  description: string;
  status: TaskStatus;
  date: string; // YYYY-MM-DD
  created_at: string;
  updated_at: string;
  started_at: string | null;
  completed_at: string | null;
}

export interface TaskInput {
  title: TaskTitle;
  date: string;
  description?: string;
  status?: TaskStatus;
}


/** Error carrying the backend's message, e.g. 403 "This task's date has passed..." */
export class DayLockApiError extends Error {
  readonly status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = "DayLockApiError";
    this.status = status;
  }
}

// reusable function this function work is Handle asynchronous requests to the DayLock API, including error handling and JSON parsing.
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });

  if (!res.ok) {
    const body = await res.json().catch(() => null);
    const detail =
      typeof body?.detail === "string"
        ? body.detail // 403 / 400 / 404 from our routes
        : Array.isArray(body?.detail)
          ? body.detail.map((d: { msg: string }) => d.msg).join("; ") // 422 validation
          : res.statusText;
    throw new DayLockApiError(detail, res.status);
  }

  return (res.status === 204 ? undefined : await res.json()) as T;
}

export const api = {
  tasksForDate: (date: string) => request<Task[]>(`/api/tasks?date=${encodeURIComponent(date)}`),

  getTask: (id: number) => request<Task>(`/api/tasks/${id}`),

  createTask: (input: TaskInput) =>
    request<Task>("/api/tasks", { method: "POST", body: JSON.stringify(input) }),

  updateTask: (id: number, changes: Partial<TaskInput>) =>
    request<Task>(`/api/tasks/${id}`, { method: "PUT", body: JSON.stringify(changes) }),

  calendar: (year: number, month: number) =>
    request<Record<string, unknown>>(`/api/calendar/${year}/${month}`),

  history: (params: { action?: string; to_status?: TaskStatus; limit?: number } = {}) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== undefined).map(([k, v]) => [k, String(v)]),
    );
    return request<Record<string, unknown>>(`/api/history?${qs}`);
  },

  summary: (today?: string) =>
    request<Record<string, unknown>>(`/api/history/summary${today ? `?today=${today}` : ""}`),
};