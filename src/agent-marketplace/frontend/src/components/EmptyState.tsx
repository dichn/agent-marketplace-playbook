import type { ReactNode } from 'react'
import css from './EmptyState.module.css'

interface Props {
  title: string
  message?: string
  action?: ReactNode
}

export function EmptyState({ title, message, action }: Props) {
  return (
    <div className={css.root}>
      <div className={css.icon} aria-hidden="true">
        <svg width="28" height="28" viewBox="0 0 24 24" fill="none">
          <rect x="3" y="7" width="18" height="13" rx="2" stroke="currentColor" strokeWidth="1.5" />
          <path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" stroke="currentColor" strokeWidth="1.5" />
          <path d="M9 13h6M9 16h6" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
        </svg>
      </div>
      <h3 className={css.title}>{title}</h3>
      {message && <p className={css.message}>{message}</p>}
      {action && <div className={css.action}>{action}</div>}
    </div>
  )
}
