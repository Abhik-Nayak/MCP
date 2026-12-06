import { STATUS_LABEL, type TaskStatus } from '../types'

interface Props {
  done: number
  in_progress: number
  pending: number
  height?: 4 | 8
}

const ORDER: TaskStatus[] = ['done', 'in_progress', 'pending']

/** Thin segmented bar: one whole split by status. Zero-width parts are not drawn. */
export default function StatusBar({ height = 4, ...counts }: Props) {
  const total = counts.done + counts.in_progress + counts.pending
  if (!total) return null
  const label = ORDER.filter((s) => counts[s])
    .map((s) => `${counts[s]} ${STATUS_LABEL[s].toLowerCase()}`)
    .join(', ')
  return (
    <div className="segbar" style={{ height }} role="img" aria-label={label} title={label}>
      {ORDER.map((s) =>
        counts[s] ? <span key={s} className={`seg st-${s}`} style={{ flexGrow: counts[s] }} /> : null,
      )}
    </div>
  )
}
