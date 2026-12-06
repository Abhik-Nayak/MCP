import { useCallback, useEffect, useState } from 'react'
import { api } from './api'
import Calendar from './components/Calendar'
import DayPanel from './components/DayPanel'
import HistoryView from './components/HistoryView'
import { todayISO } from './dates'
import type { DaySummary } from './types'

type Tab = 'calendar' | 'history'

export default function App() {
  const today = todayISO()
  const [year, month] = today.split('-').map(Number) // current month only
  const [tab, setTab] = useState<Tab>('calendar')
  const [selected, setSelected] = useState(today)
  const [days, setDays] = useState<DaySummary[]>([])
  const [version, setVersion] = useState(0) // bump to refetch after a change
  const [error, setError] = useState<string | null>(null)

  const run = useCallback(async (fn: () => Promise<void>) => {
    setError(null)
    try {
      await fn()
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    }
  }, [])

  const onChanged = useCallback(() => setVersion((v) => v + 1), [])

  useEffect(() => {
    run(async () => setDays((await api.calendar(year, month)).days))
  }, [year, month, version, run])

  return (
    <main className="container">
      <header className="app-head">
        <h1>Tasks</h1>
        <nav className="tabs" role="tablist">
          <button role="tab" aria-selected={tab === 'calendar'} className={tab === 'calendar' ? 'active' : ''} onClick={() => setTab('calendar')}>
            Calendar
          </button>
          <button role="tab" aria-selected={tab === 'history'} className={tab === 'history' ? 'active' : ''} onClick={() => setTab('history')}>
            History
          </button>
        </nav>
      </header>

      {error && (
        <div className="error" role="alert">
          {error}
          <button className="link" onClick={() => setError(null)}>
            Dismiss
          </button>
        </div>
      )}

      {tab === 'calendar' ? (
        <div className="calendar-layout">
          <Calendar year={year} month={month} days={days} selected={selected} today={today} onSelect={setSelected} />
          <DayPanel date={selected} today={today} version={version} onChanged={onChanged} run={run} />
        </div>
      ) : (
        <HistoryView today={today} version={version} run={run} />
      )}
    </main>
  )
}
