import { test, expect } from './fixtures/auth'

/**
 * Chains the full PRD user workflow (section 2.4) in one continuous test:
 *
 *   1. Auth      — signs in via the dev-auth bypass
 *   2. Discover  — browses the Agent Catalog
 *   3. Deploy    — deploys "Test K8s Agent" (no required env vars, kept
 *                  simple since deploy.spec.ts already covers the env-var
 *                  validation path in isolation)
 *   4. Manage    — verifies the new deployment appears, then stops and
 *                  deletes it
 *
 * All backend calls that would otherwise require a real Kubernetes cluster
 * are mocked via `page.route()`. Set E2E_REAL_BACKEND=1 to skip the mocks
 * below and exercise the real backend end-to-end (optionally itself pointed
 * at a real cluster via TEST_REAL_CLUSTER=1) — see docs/deployment.md.
 */

const REAL_BACKEND = process.env.E2E_REAL_BACKEND === '1'

const DEPLOYED = {
  id: 'test-agent-k8s',
  name: 'test-agent-k8s',
  agentId: 'test-agent-k8s',
  agentDisplayName: 'test-agent-k8s',
  owner: 'developer',
  namespace: 'agent-user-developer',
  status: 'Running',
  url: 'https://test-agent-k8s.apps.example.com',
  createdAt: new Date().toISOString(),
  replicas: 1,
  readyReplicas: 1,
}

test('full workflow: auth -> discover -> deploy -> manage -> stop -> delete', async ({ page, gotoAuthenticated }) => {
  let deployed = false
  let stopped = false
  let deleted = false

  if (!REAL_BACKEND) {
    await page.route('**/api/v1/user/namespace/status', (route) =>
      route.fulfill({ json: { namespace: 'agent-user-developer', ready: true } }),
    )

    await page.route('**/api/v1/deployments', (route) => {
      if (route.request().method() === 'GET') {
        if (deleted || !deployed) return route.fulfill({ json: [] })
        const current = stopped ? { ...DEPLOYED, status: 'Stopped', replicas: 0, readyReplicas: 0 } : DEPLOYED
        return route.fulfill({ json: [current] })
      }
      if (route.request().method() === 'POST') {
        deployed = true
        return route.fulfill({ status: 201, json: DEPLOYED })
      }
      return route.fallback()
    })

    await page.route('**/api/v1/deployments/test-agent-k8s', (route) => {
      if (route.request().method() === 'PATCH') {
        stopped = true
        return route.fulfill({ json: { ...DEPLOYED, status: 'Stopped', replicas: 0, readyReplicas: 0 } })
      }
      if (route.request().method() === 'DELETE') {
        deleted = true
        return route.fulfill({ status: 204 })
      }
      return route.fallback()
    })
  }

  // 1. Auth + 2. Discover
  await gotoAuthenticated('/catalog')
  await expect(page.getByRole('heading', { name: 'Agent Catalog' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Test K8s Agent', level: 3 })).toBeVisible()

  // 3. Deploy
  const card = page.locator('article', { hasText: 'Test K8s Agent' })
  await card.getByRole('button', { name: 'Deploy' }).click()
  await expect(page.getByRole('heading', { name: 'Deploy Test K8s Agent' })).toBeVisible()
  await page.getByLabel('AGENT NAME').fill('test-agent-k8s')
  await page.getByRole('dialog').getByRole('button', { name: 'Deploy' }).click()

  await expect(page).toHaveURL(/\/deployments$/)

  // 4. Manage — verify it appears
  await expect(page.getByText('test-agent-k8s').first()).toBeVisible()
  await expect(page.getByText('Running')).toBeVisible()

  // Stop it
  await page.getByRole('button', { name: 'Actions' }).click()
  await page.getByRole('menuitem', { name: 'Stop' }).click()
  await expect(page.getByText('Stopped')).toBeVisible()

  // Delete it
  page.once('dialog', (dialog) => dialog.accept())
  await page.getByRole('button', { name: 'Actions' }).click()
  await page.getByRole('menuitem', { name: 'Delete' }).click()
  await expect(page.getByText('No deployments yet')).toBeVisible()
})
