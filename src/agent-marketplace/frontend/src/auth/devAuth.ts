/**
 * Test-only Keycloak bypass — shared between `AuthProvider` and the API
 * client so both agree on when it's active and what token to use.
 *
 * Navigating to `?dev-auth` in a Vite dev build skips the real Keycloak flow
 * and authenticates the session with a static token, which the backend's
 * `APP_ENV=development` mode accepts from any caller. This lets E2E tests
 * (frontend/e2e/) exercise the full authenticated app without running
 * Keycloak. Gated on `import.meta.env.DEV` so this is tree-shaken out of
 * production builds entirely.
 *
 * The bypass is "sticky" for the rest of the browser tab session
 * (sessionStorage) once triggered once via the query param — otherwise a
 * plain reload or navigating to a URL without `?dev-auth` would fall
 * through to a real `keycloak.init()` call, which hangs/fails slowly if no
 * real Keycloak server is reachable at `VITE_KEYCLOAK_URL` (this is what
 * causes a long "Initializing session..." stall in local dev).
 */
export const DEV_AUTH_TOKEN = 'dev-token'

const STORAGE_KEY = 'agent-marketplace:dev-auth'

function hasDevAuthQueryParam(): boolean {
  return new URLSearchParams(window.location.search).has('dev-auth')
}

export function isDevAuthBypassRequested(): boolean {
  if (!import.meta.env.DEV) return false

  if (hasDevAuthQueryParam()) {
    sessionStorage.setItem(STORAGE_KEY, '1')
    return true
  }

  return sessionStorage.getItem(STORAGE_KEY) === '1'
}

/** Called on sign-out so a subsequent reload doesn't immediately re-authenticate. */
export function clearDevAuthBypass(): void {
  sessionStorage.removeItem(STORAGE_KEY)
}
