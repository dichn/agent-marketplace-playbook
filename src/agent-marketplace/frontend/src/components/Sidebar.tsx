import { NavLink } from 'react-router-dom'
import css from './Sidebar.module.css'

const NAV_ITEMS = [
  { to: '/catalog', label: 'Catalog', icon: <CatalogIcon /> },
  { to: '/deployments', label: 'Deployments', icon: <DeploymentsIcon /> },
  { to: '/api-keys', label: 'API Keys', icon: <KeyIcon /> },
]

export function Sidebar() {
  return (
    <nav className={css.root} aria-label="Primary">
      {NAV_ITEMS.map((item) => (
        <NavLink
          key={item.to}
          to={item.to}
          className={({ isActive }) => `${css.link} ${isActive ? css.linkActive : ''}`}
        >
          <span className={css.linkIcon}>{item.icon}</span>
          {item.label}
        </NavLink>
      ))}
    </nav>
  )
}

function CatalogIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 18 18" fill="none" aria-hidden="true">
      <rect x="2" y="2" width="6" height="6" rx="1.2" stroke="currentColor" strokeWidth="1.4" />
      <rect x="10" y="2" width="6" height="6" rx="1.2" stroke="currentColor" strokeWidth="1.4" />
      <rect x="2" y="10" width="6" height="6" rx="1.2" stroke="currentColor" strokeWidth="1.4" />
      <rect x="10" y="10" width="6" height="6" rx="1.2" stroke="currentColor" strokeWidth="1.4" />
    </svg>
  )
}

function DeploymentsIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 18 18" fill="none" aria-hidden="true">
      <rect x="2" y="3" width="14" height="3.5" rx="1" stroke="currentColor" strokeWidth="1.4" />
      <rect x="2" y="8.25" width="14" height="3.5" rx="1" stroke="currentColor" strokeWidth="1.4" />
      <rect x="2" y="13.5" width="14" height="3.5" rx="1" stroke="currentColor" strokeWidth="1.4" />
    </svg>
  )
}

function KeyIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 18 18" fill="none" aria-hidden="true">
      <circle cx="5.5" cy="5.5" r="3" stroke="currentColor" strokeWidth="1.4" />
      <path
        d="M7.7 7.7L15.5 15.5M11.5 11.5L13 10M13.5 13.5L15 12"
        stroke="currentColor"
        strokeWidth="1.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  )
}
