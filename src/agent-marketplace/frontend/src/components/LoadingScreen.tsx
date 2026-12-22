import css from './LoadingScreen.module.css'

interface Props {
  message?: string
}

export function LoadingScreen({ message = 'Loading...' }: Props) {
  return (
    <div className={css.root} role="status" aria-label={message}>
      <div className={css.spinner} aria-hidden="true" />
      <span className={css.message}>{message}</span>
    </div>
  )
}
