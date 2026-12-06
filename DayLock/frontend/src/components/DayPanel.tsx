import { useEffect, useState } from 'react'
import { api } from '../api'
import { formatDay } from '../dates'
import type { Task, TaskInput, TaskStatus } from '../types'
import StatusBadge from './StatusBadge'
import TaskForm from './TaskForm'

interface Props {
  date: string
  today: string
  version: number
  onChanged: () => void
  run: (fn: () => Promise<void>) => Promise<void>
}

const NEXT: Record<TaskStatus, { to: TaskStatus; label: string }> = {
  pending: { to: 'in_progress', label: 'Start' },
  in_progress: { to: 'done', label: 'Finish' },
  done: { to: 'pending', label: 'Reopen' },
}

export default function DayPanel({ date, today, version, onChanged, run }: Props) {
  const [tasks, setTasks] = useState<Task[]>([])
  const [loading, setLoading] = useState(true)
  const [editing, setEditing] = useState<Task | null>(null)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    run(async () => {
      const list = await api.tasksForDate(date)
      if (!cancelled) setTasks(list)
    }).finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [date, version, run])

  useEffect(() => setEditing(null), [date])

  async function handleSubmit(data: TaskInput) {
    await run(async () => {
      if (editing) {
        await api.update(editing.id, data)
        setEditing(null)
      } else {
        await api.create(data)
      }
      onChanged()
    })
  }

  const advance = (t: Task) =>
    run(async () => {
      await api.update(t.id, { status: NEXT[t.status].to })
      onChanged()
    })

  const remove = (t: Task) =>
    run(async () => {
      await api.remove(t.id)
      if (editing?.id === t.id) setEditing(null)
      onChanged()
    })

  const heading = date === today ? `Today · ${formatDay(date)}` : formatDay(date)
  const isPast = date < today
  return (
    <section className="card day-panel">
      <div className="title-row">
        <h2>{heading}</h2>
        {isPast && (
          <span className="locked" title="Tasks on past days can't be changed">
            🔒 Read-only
          </span>
        )}
      </div>
      {isPast && <p className="muted note">This day has passed, so its tasks can no longer be changed.</p>}

      {loading ? (
        <p className="muted">Loading…</p>
      ) : tasks.length === 0 ? (
        <p className="muted">No tasks for this day.</p>
      ) : (
        <ul className="list">
          {tasks.map((t) => (
            <li key={t.id} className={t.status === 'done' ? 'done' : ''}>
              <div className="body">
                <div className="title-row">
                  <strong>{t.title}</strong>
                  <StatusBadge status={t.status} />
                </div>
                {t.description && <p>{t.description}</p>}
              </div>
              {!isPast && (
                <div className="row-actions">
                  <button onClick={() => advance(t)} className={t.status === 'done' ? 'secondary' : ''}>
                    {NEXT[t.status].label}
                  </button>
                  <button className="secondary" onClick={() => setEditing(t)}>
                    Edit
                  </button>
                  <button className="danger" onClick={() => remove(t)}>
                    Delete
                  </button>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}

      {!isPast && (
        <>
          <hr />
          <TaskForm editing={editing} defaultDate={date} today={today} onSubmit={handleSubmit} onCancel={() => setEditing(null)} />
        </>
      )}
    </section>
  )
}
