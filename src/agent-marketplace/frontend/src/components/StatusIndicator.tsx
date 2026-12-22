import css from './StatusIndicator.module.css'

type Tone = 'success' | 'warning' | 'error' | 'neutral'

interface Props {
  tone: Tone
  children: string
}

/** Generic dot + text indicator for non-deployment states (cluster/namespace connectivity, etc). */
export function StatusIndicator({ tone, children }: Props) {
  return (
    <span className={`${css.root} ${css[tone]}`}>
      <span className={css.dot} aria-hidden="true" />
      {children}
    </span>
  )
}
