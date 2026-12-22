import { useEffect, useRef, useState, type ReactNode } from 'react'
import css from './ActionMenu.module.css'

export interface ActionMenuItem {
  key: string
  label: string
  icon?: (props: { className?: string }) => ReactNode
  onSelect: () => void
  danger?: boolean
  disabled?: boolean
}

interface Props {
  items: ActionMenuItem[]
  disabled?: boolean
  loading?: boolean
}

export function ActionMenu({ items, disabled = false, loading = false }: Props) {
  const [open, setOpen] = useState(false)
  const rootRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    function handleClick(e: MouseEvent) {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) setOpen(false)
    }
    function handleKey(e: KeyboardEvent) {
      if (e.key === 'Escape') setOpen(false)
    }
    document.addEventListener('mousedown', handleClick)
    document.addEventListener('keydown', handleKey)
    return () => {
      document.removeEventListener('mousedown', handleClick)
      document.removeEventListener('keydown', handleKey)
    }
  }, [open])

  return (
    <div ref={rootRef} className={css.root}>
      <button
        className={css.trigger}
        type="button"
        aria-label="Actions"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        disabled={disabled || loading}
      >
        {loading ? <span className={css.spinner} aria-hidden="true" /> : <KebabIcon className={css.kebabIcon} />}
      </button>

      {open && (
        <div className={css.menu} role="menu">
          {items.map(({ key, label, icon: Icon, onSelect, danger, disabled: itemDisabled }) => (
            <button
              key={key}
              role="menuitem"
              type="button"
              className={`${css.item} ${danger ? css.itemDanger : ''}`}
              disabled={itemDisabled}
              onClick={() => {
                setOpen(false)
                onSelect()
              }}
            >
              {Icon && <Icon className={css.itemIcon} />}
              {label}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

function KebabIcon({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">
      <circle cx="8" cy="3" r="1.4" />
      <circle cx="8" cy="8" r="1.4" />
      <circle cx="8" cy="13" r="1.4" />
    </svg>
  )
}

export function StopIcon({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 16 16" fill="none" aria-hidden="true">
      <rect x="3.5" y="3.5" width="9" height="9" rx="1.5" stroke="currentColor" strokeWidth="1.3" />
    </svg>
  )
}

export function RestartIcon({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 16 16" fill="none" aria-hidden="true">
      <path
        d="M12.5 5.5A5 5 0 1 0 13 8"
        stroke="currentColor"
        strokeWidth="1.3"
        strokeLinecap="round"
      />
      <path d="M12.7 2.5v3.3h-3.3" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

export function DeleteIcon({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 16 16" fill="none" aria-hidden="true">
      <path
        d="M3.5 5h9M6.5 5V3.5A1 1 0 0 1 7.5 2.5h1A1 1 0 0 1 9.5 3.5V5M6.5 7.5v4M9.5 7.5v4M4.5 5l.6 7.5A1 1 0 0 0 6.1 13.5h3.8a1 1 0 0 0 1-1.4L12 5"
        stroke="currentColor"
        strokeWidth="1.3"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  )
}
