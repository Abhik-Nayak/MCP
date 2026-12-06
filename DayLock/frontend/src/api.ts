import type {
  CalendarMonth,
  HistoryAction,
  HistoryPage,
  Task,
  TaskInput,
  TaskStatus,
  TrackerSummary,
} from './types'

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json' },
    ...init,
  })
  if (!res.ok) {
    let message = `Request failed (${res.status})`
    try {
      const body = await res.json()
      if (typeof body.detail === 'string') message = body.detail
      else if (Array.isArray(body.detail)) message = body.detail.map((d: { msg: string }) => d.msg).join(', ')
    } catch {
      /* ignore non-JSON error bodies */
    }
    throw new Error(message)
  }
  return (res.status === 204 ? undefined : await res.json()) as T
}

function qs(params: Record<string, string | number | undefined>) {
  const entries = Object.entries(params).filter(([, v]) => v !== undefined && v !== '')
  return entries.length ? '?' + new URLSearchParams(entries.map(([k, v]) => [k, String(v)])).toString() : ''
}

export const api = {
  tasksForDate: (date: string) => request<Task[]>(`/api/tasks${qs({ date })}`),
  create: (data: TaskInput) => request<Task>('/api/tasks', { method: 'POST', body: JSON.stringify(data) }),
  update: (id: number, data: Partial<TaskInput>) =>
    request<Task>(`/api/tasks/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
  remove: (id: number) => request<void>(`/api/tasks/${id}`, { method: 'DELETE' }),

  calendar: (year: number, month: number) => request<CalendarMonth>(`/api/calendar/${year}/${month}`),

  history: (opts: { action?: HistoryAction; to_status?: TaskStatus; limit?: number; offset?: number }) =>
    request<HistoryPage>(`/api/history${qs(opts)}`),
  summary: (today: string) => request<TrackerSummary>(`/api/history/summary${qs({ today })}`),
}
