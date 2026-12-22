import { useEffect, useRef, useState, type ReactNode } from 'react'
import keycloak from './keycloak'
import { AuthContext, type AuthContextValue } from './AuthContext'
import { exchangeToken } from './tokenExchange'
import { DEV_AUTH_TOKEN, clearDevAuthBypass, isDevAuthBypassRequested } from './devAuth'

const TOKEN_REFRESH_INTERVAL_MS = 60_000
const TOKEN_MIN_VALIDITY_SECONDS = 30

const DEV_AUTH_PROFILE = {
  username: 'developer',
  email: 'developer@example.com',
  firstName: 'Dev',
  lastName: 'User',
  roles: ['agent-marketplace-user'],
}

interface Props {
  children: ReactNode
}

export function AuthProvider({ children }: Props) {
  const [isInitializing, setIsInitializing] = useState(true)
  const [isAuthenticated, setIsAuthenticated] = useState(false)
  const [token, setToken] = useState<string | undefined>(undefined)
  const [devAuthActive, setDevAuthActive] = useState(false)
  const refreshTimer = useRef<ReturnType<typeof setInterval> | null>(null)
  const initialized = useRef(false)

  useEffect(() => {
    if (initialized.current) return
    initialized.current = true

    if (isDevAuthBypassRequested()) {
      setDevAuthActive(true)
      setIsAuthenticated(true)
      setToken(DEV_AUTH_TOKEN)
      setIsInitializing(false)
      return
    }

    keycloak.onTokenExpired = () => {
      keycloak.updateToken(TOKEN_MIN_VALIDITY_SECONDS).then((refreshed) => {
        if (refreshed) setToken(keycloak.token)
      }).catch(() => {
        setIsAuthenticated(false)
        setToken(undefined)
      })
    }

    keycloak
      .init({
        onLoad: 'check-sso',
        silentCheckSsoRedirectUri: `${window.location.origin}/silent-check-sso.html`,
        pkceMethod: 'S256',
        checkLoginIframe: false,
      })
      .then((authenticated) => {
        setIsAuthenticated(authenticated)
        setToken(keycloak.token)
        setIsInitializing(false)

        if (authenticated) {
          startTokenRefresh()
        }
      })
      .catch(() => {
        setIsInitializing(false)
      })

    return () => {
      if (refreshTimer.current) clearInterval(refreshTimer.current)
    }
  }, [])

  function startTokenRefresh() {
    refreshTimer.current = setInterval(() => {
      keycloak.updateToken(TOKEN_MIN_VALIDITY_SECONDS).then((refreshed) => {
        if (refreshed) setToken(keycloak.token)
      }).catch(() => {
        setIsAuthenticated(false)
        setToken(undefined)
      })
    }, TOKEN_REFRESH_INTERVAL_MS)
  }

  function login() {
    keycloak.login({ redirectUri: window.location.origin })
  }

  function logout() {
    if (refreshTimer.current) clearInterval(refreshTimer.current)
    if (devAuthActive) {
      // No real Keycloak session exists to redirect to — just reset locally,
      // and clear the sticky bypass flag so the next load doesn't silently
      // re-authenticate as the dev user.
      clearDevAuthBypass()
      setIsAuthenticated(false)
      setToken(undefined)
      return
    }
    keycloak.logout({ redirectUri: window.location.origin })
  }

  const roles: string[] = devAuthActive
    ? DEV_AUTH_PROFILE.roles
    : keycloak.tokenParsed?.realm_access?.roles ?? []

  const value: AuthContextValue = {
    isAuthenticated,
    isInitializing,
    token,
    userProfile: devAuthActive
      ? DEV_AUTH_PROFILE
      : {
          username: keycloak.tokenParsed?.preferred_username,
          email: keycloak.tokenParsed?.email,
          firstName: keycloak.tokenParsed?.given_name,
          lastName: keycloak.tokenParsed?.family_name,
          roles,
        },
    login,
    logout,
    exchangeToken,
    keycloak,
  }

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
