import { test as base, expect } from '@playwright/test'

/**
 * Extends Playwright's `test` with a `gotoAuthenticated` helper that
 * navigates using the `?dev-auth` bypass (see `src/auth/devAuth.ts` and
 * `src/auth/AuthProvider.tsx`) so specs don't need a running Keycloak
 * instance. Only the *initial* navigation needs the query param — use
 * in-app link/button clicks for any further navigation within a test so
 * the authenticated SPA session isn't reset by a plain `page.goto()`.
 */
interface AuthFixtures {
  gotoAuthenticated: (path?: string) => Promise<void>
}

export const test = base.extend<AuthFixtures>({
  gotoAuthenticated: async ({ page }, use) => {
    await use(async (path: string = '/catalog') => {
      const separator = path.includes('?') ? '&' : '?'
      await page.goto(`${path}${separator}dev-auth`)
    })
  },
})

export { expect }
