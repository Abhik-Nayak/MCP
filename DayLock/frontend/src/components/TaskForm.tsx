import { useEffect, useState, type FormEvent } from 'react'
import { STATUS_LABEL, TASK_TITLES, type Task, type TaskInput, type TaskStatus } from '../types'

interface Props {
  editing: Task | null
  defaultDate: string
  today: string
  onSubmit: (data: TaskInput) => Promise<void>
  onCancel: () => void
}

export default function TaskForm({ editing, defaultDate, today, onSubmit, onCancel }: Props) {
  const blank = (): TaskInput => ({ title: '', description: '', status: 'pending', date: defaultDate })
  const [form, setForm] = useState<TaskInput>(blank)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    setForm(
      editing
        ? { title: editing.title, description: editing.description, status: editing.status, date: editing.date }
        : blank(),
    )
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [editing, defaultDate])

  const pastDate = form.date !== '' && form.date < today

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    if (!form.title.trim()) return
    setSaving(true)
    try {
      await onSubmit(form)
      if (!editing) setForm(blank())
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="form" onSubmit={handleSubmit}>
      <h3>{editing ? 'Edit task' : 'New task'}</h3>
      <select
        aria-label="Title"
        value={form.title}
        onChange={(e) => setForm({ ...form, title: e.target.value })}
        required
      >
        <option value="" disabled>
          Select a task…
        </option>
        {TASK_TITLES.map((t) => (
          <option key={t} value={t}>
            {t}
          </option>
        ))}
      </select>
      <textarea
        placeholder="Details (optional), e.g. n8n + LLM chatbot, 1 hr legs"
        value={form.description}
        maxLength={2000}
        rows={2}
        onChange={(e) => setForm({ ...form, description: e.target.value })}
      />
      <div className="form-row">
        <label>
          Date
          <input
            type="date"
            value={form.date}
            min={today}
            required
            aria-invalid={pastDate}
            onChange={(e) => setForm({ ...form, date: e.target.value })}
          />
          {pastDate && <span className="field-error">Pick today or a later date</span>}
        </label>
        <label>
          Status
          <select value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value as TaskStatus })}>
            {(Object.keys(STATUS_LABEL) as TaskStatus[]).map((s) => (
              <option key={s} value={s}>
                {STATUS_LABEL[s]}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className="actions">
        <button type="submit" disabled={saving || !form.title.trim() || !form.date || pastDate}>
          {saving ? 'Saving…' : editing ? 'Save changes' : 'Add task'}
        </button>
        {editing && (
          <button type="button" className="secondary" onClick={onCancel}>
            Cancel
          </button>
        )}
      </div>
    </form>
  )
}
