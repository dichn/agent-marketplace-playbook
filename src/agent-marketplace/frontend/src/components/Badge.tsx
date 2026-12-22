import type { ReactNode } from 'react'
import type { DeploymentStatus } from '@/types/deployment'
import css from './Badge.module.css'

interface TagProps {
  children: ReactNode
}

/** Neutral pill tag — used for catalog agent labels (e.g. "data", "research"). */
export function Tag({ children }: TagProps) {
  return <span className={css.tag}>{children}</span>
}

const STATUS_CLASS: Record<DeploymentStatus, string> = {
  Running: css.statusRunning,
  Stopped: css.statusStopped,
  Error: css.statusError,
  Pending: css.statusPending,
  Unknown: css.statusUnknown,
}

interface StatusBadgeProps {
  status: DeploymentStatus
}

/** Colored status pill for deployment lifecycle state (Running/Stopped/Error/...). */
export function StatusBadge({ status }: StatusBadgeProps) {
  return (
    <span className={`${css.status} ${STATUS_CLASS[status]}`}>
      <span className={css.statusDot} aria-hidden="true" />
      {status}
    </span>
  )
}
