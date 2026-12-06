import { toISODate } from '../dates'
import type { DaySummary } from '../types'
import StatusBar from './StatusBar'

interface Props {
  year: number
  month: number // 1-12
  days: DaySummary[]
  selected: string
  today: string
  onSelect: (date: string) => void
}

const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

export default function Calendar({ year, month, days, selected, today, onSelect }: Props) {
  const first = new Date(year, month - 1, 1)
  const daysInMonth = new Date(year, month, 0).getDate()
  const leading = (first.getDay() + 6) % 7 // Monday-first offset
  const byDay = new Map(days.map((d) => [d.day, d]))
  const title = first.toLocaleDateString(undefined, { month: 'long', year: 'numeric' })

  return (
    <section className="card calendar">
      <div className="calendar-head">
        <h2>{title}</h2>
        <ul className="legend" aria-label="Status legend">
          <li><span className="dot st-done" />Done</li>
          <li><span className="dot st-in_progress" />In progress</li>
          <li><span className="dot st-pending" />Pending</li>
        </ul>
      </div>

      <div className="grid" role="grid" aria-label={title}>
        {WEEKDAYS.map((w) => (
          <div key={w} className="weekday" role="columnheader">
            {w}
          </div>
        ))}
        {Array.from({ length: leading }, (_, i) => (
          <div key={`blank-${i}`} className="cell blank" />
        ))}
        {Array.from({ length: daysInMonth }, (_, i) => {
          const day = i + 1
          const iso = toISODate(new Date(year, month - 1, day))
          const s = byDay.get(day)
          const open = s ? s.total - s.done : 0
          const overdue = iso < today && open > 0
          const cls = ['cell', iso === today && 'today', iso === selected && 'selected', iso < today && 'past']
            .filter(Boolean)
            .join(' ')
          const label = `${iso}${iso === today ? ' (today)' : ''}: ${s ? `${s.total} task${s.total > 1 ? 's' : ''}, ${s.done} done` : 'no tasks'}${overdue ? `, ${open} overdue` : ''}`
          return (
            <button key={day} className={cls} onClick={() => onSelect(iso)} aria-label={label} aria-pressed={iso === selected}>
              <span className="daynum">
                {day}
                {overdue && (
                  <span className="overdue-mark" title={`${open} unfinished`} aria-hidden="true">
                    !
                  </span>
                )}
              </span>
              {s && (
                <>
                  <span className="count">
                    {s.done}/{s.total}
                  </span>
                  <StatusBar done={s.done} in_progress={s.in_progress} pending={s.pending} />
                </>
              )}
            </button>
          )
        })}
      </div>
    </section>
  )
}
