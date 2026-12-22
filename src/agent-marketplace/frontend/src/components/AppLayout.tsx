import { Outlet } from 'react-router-dom'
import { useAuth } from '@/auth/useAuth'
import { Sidebar } from './Sidebar'
import css from './AppLayout.module.css'

const appTitle = import.meta.env.VITE_APP_TITLE || 'Agent Marketplace'
const appLogoUrl = import.meta.env.VITE_APP_LOGO_URL

export function AppLayout() {
  const { userProfile, logout } = useAuth()

  const displayName = userProfile.firstName || userProfile.username || 'User'

  return (
    <div className={css.root}>
      <header className={css.header}>
        <div className={css.brand}>
          {appLogoUrl ? (
            <img src={appLogoUrl} alt="" className={css.brandLogoImage} />
          ) : (
            <div className={css.brandLogo} />
          )}
          <span className={css.brandTitle}>{appTitle}</span>
        </div>
        <div className={css.user}>
          <span className={css.userName}>{displayName}</span>
          <button className={css.logoutButton} onClick={logout} type="button">
            Sign out
          </button>
        </div>
      </header>

      <div className={css.body}>
        <Sidebar />
        <main className={css.content}>
          <Outlet />
        </main>
      </div>
    </div>
  )
}
