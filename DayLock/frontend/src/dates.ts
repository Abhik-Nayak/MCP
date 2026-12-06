const pad = (n: number) => String(n).padStart(2, '0')

/** Local-time YYYY-MM-DD (not UTC, so "today" matches the user's clock). */
export const toISODate = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`

export const todayISO = () => toISODate(new Date())

export const parseISODate = (s: string) => {
  const [y, m, d] = s.split('-').map(Number)
  return new Date(y, m - 1, d)
}

export const formatDay = (s: string) =>
  parseISODate(s).toLocaleDateString(undefined, { weekday: 'short', month: 'short', day: 'numeric', year: 'numeric' })

export const formatShortDay = (s: string) =>
  parseISODate(s).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })

export const formatTime = (iso: string) =>
  new Date(iso).toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' })

/** Local calendar date of a UTC timestamp. */
export const localDateOf = (iso: string) => toISODate(new Date(iso))
