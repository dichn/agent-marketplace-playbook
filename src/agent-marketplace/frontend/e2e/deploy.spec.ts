import { test, expect } from './fixtures/auth'

/**
 * "Deploy" step of the PRD user workflow (section 2.4) — filling in the
 * Deploy Wizard's env vars and submitting. The POST is mocked so this spec
 * doesn't need a real Kubernetes cluster; deployments.spec.ts covers the
 * resulting Deployments page in detail.
 */

test('deploy wizard opens with the selected agent name in the title', async ({ page, gotoAuthenticated }) => {
  await gotoAuthenticated('/catalog')

  const card = page.locator('article', { hasText: 'Test Helm Agent' })
  await card.getByRole('button', { name: 'Deploy' }).click()

  await expect(page.getByRole('dialog')).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Deploy Test Helm Agent' })).toBeVisible()
  await expect(page.getByText('Required configuration')).toBeVisible()
  await expect(page.getByLabel('MODEL_API_KEY')).toBeVisible()
})

test('submitting without required env vars shows a validation error', async ({ page, gotoAuthenticated }) => {
  await gotoAuthenticated('/catalog')

  const card = page.locator('article', { hasText: 'Test Helm Agent' })
  await card.getByRole('button', { name: 'Deploy' }).click()

  await page.getByLabel('AGENT NAME').fill('test-deploy-name')
  await page.getByRole('dialog').getByRole('button', { name: 'Deploy' }).click()

  await expect(page.getByRole('alert')).toContainText('MODEL_API_KEY')
  // The wizard must stay open so the user can correct the input.
  await expect(page.getByRole('dialog')).toBeVisible()
})

test('successful deploy navigates to the Deployments page', async ({ page, gotoAuthenticated }) => {
  const created = {
    id: 'test-agent-helm',
    name: 'test-agent-helm',
    agentId: 'test-agent-helm',
    agentDisplayName: 'test-agent-helm',
    owner: 'developer',
    namespace: 'agent-user-developer',
    status: 'Pending',
    url: null,
    createdAt: new Date().toISOString(),
    replicas: 1,
    readyReplicas: 0,
  }

  await page.route('**/api/v1/deployments', async (route) => {
    if (route.request().method() === 'POST') return route.fulfill({ status: 201, json: created })
    if (route.request().method() === 'GET') return route.fulfill({ json: [created] })
    return route.fallback()
  })
  // The Deployments page (landed on after a successful deploy) also checks
  // namespace readiness on mount — mock it so this test never reaches the
  // real backend's Kubernetes client.
  await page.route('**/api/v1/user/namespace/status', (route) =>
    route.fulfill({ json: { namespace: 'agent-user-developer', ready: true } }),
  )

  await gotoAuthenticated('/catalog')

  const card = page.locator('article', { hasText: 'Test Helm Agent' })
  await card.getByRole('button', { name: 'Deploy' }).click()

  await page.getByLabel('AGENT NAME').fill('test-agent-helm')
  await page.getByLabel('MODEL_API_KEY').fill('sk-test-secret-value')
  await page.getByRole('dialog').getByRole('button', { name: 'Deploy' }).click()

  await expect(page).toHaveURL(/\/deployments/)
})

test('a failed deploy keeps the wizard open and shows the server error', async ({ page, gotoAuthenticated }) => {
  await page.route('**/api/v1/deployments', async (route) => {
    if (route.request().method() !== 'POST') return route.fallback()
    return route.fulfill({ status: 422, json: { detail: 'Missing required environment variable(s): MODEL_API_KEY' } })
  })

  await gotoAuthenticated('/catalog')

  const card = page.locator('article', { hasText: 'Test Helm Agent' })
  await card.getByRole('button', { name: 'Deploy' }).click()
  await page.getByLabel('AGENT NAME').fill('test-agent-helm')
  await page.getByLabel('MODEL_API_KEY').fill('sk-test-secret-value')
  await page.getByRole('dialog').getByRole('button', { name: 'Deploy' }).click()

  await expect(page.getByRole('alert')).toContainText('MODEL_API_KEY')
  await expect(page).toHaveURL(/\/catalog/)
})
