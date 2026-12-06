import { useEffect, useState } from 'react'
import { api } from '../api'
import { formatDay, formatShortDay, formatTime, localDateOf } from '../dates'
import { STATUS_LABEL, type HistoryAction, type HistoryEntry, type TaskStatus, type TrackerSummary } from '../types'
import StatusBadge from './StatusBadge'
import StatusBar from './StatusBar'

interface Props {
  today: string
  version: number
  run: (fn: () => Promise<void>) => Promise<void>
}

type FilterKey = 'all' | 'finished' | 'started' | 'created' | 'edited' | 'deleted'

const FILTERS: Record<FilterKey, { label: string; action?: HistoryAction; to_status?: TaskStatus }> = {
  all: { label: 'All activity' },
  finished: { label: 'Finished', action: 'status_changed', to_status: 'done' },
  started: { label: 'Started', action: 'status_changed', to_status: 'in_progress' },
  created: { label: 'Created', action: 'created' },
  edited: { label: 'Edited', action: 'updated' },
  deleted: { label: 'Deleted', action: 'deleted' },
}

const PAGE = 30

function describe(e: HistoryEntry) {
  switch (e.action) {
    case 'created':
      return { icon: '+', text: 'Created' }
    case 'deleted':
      return { icon: '×', text: 'Deleted' }
    case 'moved':
      return { icon: '→', text: `Moved (${e.detail ?? ''})` }
    case 'updated':
      return { icon: '✎', text: `Edited ${e.detail ?? ''}` }
    case 'status_changed':
      return {
        icon: e.to_status === 'done' ? '✓' : e.to_status === 'in_progress' ? '◐' : '↺',
        text: `${STATUS_LABEL[e.from_status!]} → ${STATUS_LABEL[e.to_status!]}`,
      }
  }
}

export default function HistoryView({ today, version, run }: Props) {
  const [summary, setSummary] = useState<TrackerSummary | null>(null)
  const [filter, setFilter] = useState<FilterKey>('all')
  const [items, setItems] = useState<HistoryEntry[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    run(async () => setSummary(await api.summary(today)))
  }, [today, version, run])

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    const { action, to_status } = FILTERS[filter]
    run(async () => {
      const page = await api.history({ action, to_status, limit: PAGE, offset: 0 })
      if (cancelled) return
      setItems(page.items)
      setTotal(page.total)
    }).finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [filter, version, run])

  const loadMore = () =>
    run(async () => {
      const { action, to_status } = FILTERS[filter]
      const page = await api.history({ action, to_status, limit: PAGE, offset: items.length })
      setItems((prev) => [...prev, ...page.items])
      setTotal(page.total)
    })

  // Group log entries by the local day they happened on.
  const groups: { day: string; entries: HistoryEntry[] }[] = []
  for (const e of items) {
    const day = localDateOf(e.changed_at)
    const last = groups[groups.length - 1]
    if (last?.day === day) last.entries.push(e)
    else groups.push({ day, entries: [e] })
  }

  return (
    <>
      <section className="card">
        <h2>Tracker</h2>
        {summary && (
          <>
            <div className="tiles">
              <Tile label="Total tasks" value={summary.total} />
              <Tile label="Completed" value={summary.done} status="done" />
              <Tile label="In progress" value={summary.in_progress} status="in_progress" />
              <Tile label="Pending" value={summary.pending} status="pending" />
              <Tile label="Overdue" value={summary.overdue} critical={summary.overdue > 0} />
              <Tile label="Completion rate" value={`${Math.round(summary.completion_rate * 100)}%`} />
              <Tile label="Finished in last 7 days" value={summary.completed_last_7_days} />
            </div>
            {summary.total > 0 && (
              <div className="tracker-bar">
                <StatusBar height={8} done={summary.done} in_progress={summary.in_progress} pending={summary.pending} />
                <ul className="legend">
                  <li><span className="dot st-done" />Done {summary.done}</li>
                  <li><span className="dot st-in_progress" />In progress {summary.in_progress}</li>
                  <li><span className="dot st-pending" />Pending {summary.pending}</li>
                </ul>
              </div>
            )}
          </>
        )}
      </section>

      <section className="card">
        <div className="history-head">
          <h2>History</h2>
          <div className="filters" role="tablist" aria-label="Filter history">
            {(Object.keys(FILTERS) as FilterKey[]).map((k) => (
              <button
                key={k}
                role="tab"
                aria-selected={filter === k}
                className={filter === k ? 'chip active' : 'chip'}
                onClick={() => setFilter(k)}
              >
                {FILTERS[k].label}
              </button>
            ))}
          </div>
        </div>

        {loading ? (
          <p className="muted">Loading…</p>
        ) : items.length === 0 ? (
          <p className="muted">Nothing here yet.</p>
        ) : (
          <>
            {groups.map((g) => (
              <div key={g.day} className="history-group">
                <h3>{g.day === today ? 'Today' : formatDay(g.day)}</h3>
                <ul className="timeline">
                  {g.entries.map((e) => {
                    const d = describe(e)
                    return (
                      <li key={e.id}>
                        <span className={`tl-icon act-${e.action} ${e.to_status ? `st-${e.to_status}` : ''}`} aria-hidden="true">
                          {d.icon}
                        </span>
                        <div className="tl-body">
                          <div>
                            <strong className={e.task_id === null ? 'gone' : ''}>{e.task_title}</strong>{' '}
                            <span className="muted-inline">· task for {formatShortDay(e.task_date)}</span>
                          </div>
                          <div className="tl-meta">
                            {d.text}
                            {e.action === 'created' && e.to_status && e.to_status !== 'pending' && (
                              <> as <StatusBadge status={e.to_status} /></>
                            )}
                          </div>
                        </div>
                        <time dateTime={e.changed_at}>{formatTime(e.changed_at)}</time>
                      </li>
                    )
                  })}
                </ul>
              </div>
            ))}
            {items.length < total && (
              <button className="secondary load-more" onClick={loadMore}>
                Load more ({total - items.length} left)
              </button>
            )}
          </>
        )}
      </section>
    </>
  )
}

function Tile({ label, value, status, critical }: { label: string; value: number | string; status?: TaskStatus; critical?: boolean }) {
  return (
    <div className="tile">
      <span className="tile-label">
        {status && <span className={`dot st-${status}`} aria-hidden="true" />}
        {critical && <span className="crit-icon" aria-hidden="true">!</span>}
        {label}
      </span>
      <span className="tile-value">{value}</span>
    </div>
  )
}
