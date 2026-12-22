import { defineConfig, devices } from '@playwright/test'

/**
 * E2E config validating the PRD user workflow (Auth -> Discover -> Deploy ->
 * Manage) against the live Vite dev server + backend running in
 * `APP_ENV=development` with a mocked/fixture catalog. No real Keycloak or
 * Kubernetes cluster is required by default:
 *
 * - Auth is bypassed via the `?dev-auth` query param (frontend/src/auth/devAuth.ts)
 * - The backend's dev mode accepts the resulting static token
 * - Deployment/namespace endpoints (which need a real cluster) are mocked
 *   per-spec via `page.route()` — see deployments.spec.ts / full-workflow.spec.ts
 *
 * Set E2E_REAL_BACKEND=1 to skip route mocking in specs that support it and
 * exercise the real backend end-to-end (optionally pointed at a real cluster
 * via TEST_REAL_CLUSTER=1 on the backend process itself).
 */
export default defineConfig({
  testDir: '.',
  fullyParallel: false,
  retries: 0,
  timeout: 30_000,
  webServer: [
    {
      command: '.venv/bin/uvicorn app.main:app --port 8080',
      cwd: '../../backend',
      port: 8080,
      reuseExistingServer: true,
      timeout: 30_000,
      env: {
        APP_ENV: 'development',
        CATALOG_FILE_PATH: 'tests/fixtures/catalog.yaml',
        CORS_ORIGINS: 'http://localhost:3000',
      },
    },
    {
      command: 'npm run dev',
      cwd: '..',
      port: 3000,
      reuseExistingServer: true,
      timeout: 30_000,
    },
  ],
  use: {
    baseURL: 'http://localhost:3000',
    trace: 'on-first-retry',
  },
  // Uses the system-installed Google Chrome (channel: 'chrome') rather than
  // Playwright's bundled Chromium download — one less binary to provision on
  // a developer machine or CI runner that already has Chrome installed.
  projects: [{ name: 'chrome', use: { ...devices['Desktop Chrome'], channel: 'chrome' } }],
})
