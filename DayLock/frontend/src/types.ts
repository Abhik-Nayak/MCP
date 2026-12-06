export type TaskStatus = 'pending' | 'in_progress' | 'done'

// Title dropdown options. Keep in sync with TaskTitle in backend/app/models.py.
export const TASK_TITLES = ['Gym', 'Communication', 'AI', 'Cloud/DevOps', 'SAP BTP'] as const
export type HistoryAction = 'created' | 'updated' | 'status_changed' | 'moved' | 'deleted'

export interface Task {
  id: number
  title: string
  description: string
  status: TaskStatus
  date: string // YYYY-MM-DD
  created_at: string
  updated_at: string
  started_at: string | null
  completed_at: string | null
}

export type TaskInput = Pick<Task, 'title' | 'description' | 'status' | 'date'>

export interface DaySummary {
  day: number
  total: number
  pending: number
  in_progress: number
  done: number
}

export interface CalendarMonth {
  year: number
  month: number
  days_in_month: number
  days: DaySummary[]
}

export interface HistoryEntry {
  id: number
  task_id: number | null
  task_title: string
  task_date: string
  action: HistoryAction
  from_status: TaskStatus | null
  to_status: TaskStatus | null
  detail: string | null
  changed_at: string
}

export interface HistoryPage {
  total: number
  items: HistoryEntry[]
}

export interface TrackerSummary {
  total: number
  pending: number
  in_progress: number
  done: number
  overdue: number
  completion_rate: number
  completed_last_7_days: number
}

export const STATUS_LABEL: Record<TaskStatus, string> = {
  pending: 'Pending',
  in_progress: 'In progress',
  done: 'Done',
}

export const STATUS_ICON: Record<TaskStatus, string> = {
  pending: '○',
  in_progress: '◐',
  done: '✓',
}
