import { STATUS_ICON, STATUS_LABEL, type TaskStatus } from '../types'

export default function StatusBadge({ status }: { status: TaskStatus }) {
  return (
    <span className={`badge st-${status}`}>
      <span className="badge-icon" aria-hidden="true">
        {STATUS_ICON[status]}
      </span>
      {STATUS_LABEL[status]}
    </span>
  )
}
