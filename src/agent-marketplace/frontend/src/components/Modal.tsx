import { useEffect, type ReactNode } from 'react'
import css from './Modal.module.css'

interface Props {
  title: string
  onClose: () => void
  children: ReactNode
  footer?: ReactNode
  width?: 'md' | 'lg'
}

export function Modal({ title, onClose, children, footer, width = 'md' }: Props) {
  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [onClose])

  return (
    <div className={css.overlay} onMouseDown={onClose} role="presentation">
      <div
        className={`${css.dialog} ${width === 'lg' ? css.wide : ''}`}
        role="dialog"
        aria-modal="true"
        aria-label={title}
        onMouseDown={(event) => event.stopPropagation()}
      >
        <header className={css.header}>
          <h2 className={css.title}>{title}</h2>
          <button className={css.closeButton} onClick={onClose} type="button" aria-label="Close">
            ✕
          </button>
        </header>

        <div className={css.body}>{children}</div>

        {footer && <footer className={css.footer}>{footer}</footer>}
      </div>
    </div>
  )
}
