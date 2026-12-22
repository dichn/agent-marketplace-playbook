import { test, expect } from './fixtures/auth'

/**
 * "Manage" step of the PRD user workflow (section 2.4) — the Deployments
 * table and its lifecycle actions. All backend calls are mocked via
 * `page.route()` since exercising real Stop/Restart/Delete requires a
 * Kubernetes cluster (see full-workflow.spec.ts for the E2E_REAL_BACKEND
 * escape hatch and README notes on running against a real cluster).
 */

const SAMPLE_DEPLOYMENT = {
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

test.beforeEach(async ({ page }) => {
  await page.route('**/api/v1/user/namespace/status', (route) =>
    route.fulfill({ json: { namespace: 'agent-user-developer', ready: true } }),
  )
})

test('renders a deployment row with name, status, and clickable URL', async ({ page, gotoAuthenticated }) => {
  await page.route('**/api/v1/deployments', (route) => {
    if (route.request().method() !== 'GET') return route.fallback()
    return route.fulfill({ json: [SAMPLE_DEPLOYMENT] })
  })

  await gotoAuthenticated('/deployments')

  await expect(page.getByText('test-agent-k8s').first()).toBeVisible()
  await expect(page.getByText('Running')).toBeVisible()
  const link = page.getByRole('link', { name: 'Agent Endpoint' })
  await expect(link).toBeVisible()
  await expect(link).toHaveAttribute('href', SAMPLE_DEPLOYMENT.url)
})

test('name column strips the auto-deploy agent-type prefix, showing only what the user typed', async ({
  page,
  gotoAuthenticated,
}) => {
  const autoDeployed = {
    ...SAMPLE_DEPLOYMENT,
    id: 'openclaw-alice-test',
    name: 'openclaw-alice-test',
    agentId: 'openclaw-standard',
    agentDisplayName: 'OpenClaw',
  }
  await page.route('**/api/v1/deployments', (route) => {
    if (route.request().method() !== 'GET') return route.fallback()
    return route.fulfill({ json: [autoDeployed] })
  })

  await gotoAuthenticated('/deployments')

  await expect(page.getByText('alice-test', { exact: true })).toBeVisible()
  await expect(page.getByText('openclaw-alice-test')).not.toBeVisible()
  await expect(page.getByText('OpenClaw', { exact: true })).toBeVisible()
})

test('empty state is shown when there are no deployments', async ({ page, gotoAuthenticated }) => {
  await page.route('**/api/v1/deployments', (route) => {
    if (route.request().method() !== 'GET') return route.fallback()
    return route.fulfill({ json: [] })
  })

  await gotoAuthenticated('/deployments')

  await expect(page.getByText('No deployments yet')).toBeVisible()
})

test('stop sends the correct PATCH payload and updates the row status', async ({ page, gotoAuthenticated }) => {
  let stopped = false
  let patchBody: unknown = null

  await page.route('**/api/v1/deployments', (route) => {
    if (route.request().method() !== 'GET') return route.fallback()
    const deployment = stopped ? { ...SAMPLE_DEPLOYMENT, status: 'Stopped', replicas: 0, readyReplicas: 0 } : SAMPLE_DEPLOYMENT
    return route.fulfill({ json: [deployment] })
  })
  await page.route('**/api/v1/deployments/test-agent-k8s', async (route) => {
    if (route.request().method() !== 'PATCH') return route.fallback()
    patchBody = route.request().postDataJSON()
    stopped = true
    return route.fulfill({ json: { ...SAMPLE_DEPLOYMENT, status: 'Stopped', replicas: 0, readyReplicas: 0 } })
  })

  await gotoAuthenticated('/deployments')
  await page.getByRole('button', { name: 'Actions' }).click()
  await page.getByRole('menuitem', { name: 'Stop' }).click()

  await expect.poll(() => patchBody).toEqual({ action: 'stop' })
  await expect(page.getByText('Stopped')).toBeVisible()
})

test('restart sends the correct PATCH payload', async ({ page, gotoAuthenticated }) => {
  let patchBody: unknown = null

  await page.route('**/api/v1/deployments', (route) => {
    if (route.request().method() !== 'GET') return route.fallback()
    return route.fulfill({ json: [SAMPLE_DEPLOYMENT] })
  })
  await page.route('**/api/v1/deployments/test-agent-k8s', async (route) => {
    if (route.request().method() !== 'PATCH') return route.fallback()
    patchBody = route.request().postDataJSON()
    return route.fulfill({ json: SAMPLE_DEPLOYMENT })
  })

  await gotoAuthenticated('/deployments')
  await page.getByRole('button', { name: 'Actions' }).click()
  await page.getByRole('menuitem', { name: 'Restart' }).click()

  await expect.poll(() => patchBody).toEqual({ action: 'restart' })
})

test('delete asks for confirmation and removes the row on success', async ({ page, gotoAuthenticated }) => {
  let deleted = false

  await page.route('**/api/v1/deployments', (route) => {
    if (route.request().method() !== 'GET') return route.fallback()
    return route.fulfill({ json: deleted ? [] : [SAMPLE_DEPLOYMENT] })
  })
  await page.route('**/api/v1/deployments/test-agent-k8s', (route) => {
    if (route.request().method() !== 'DELETE') return route.fallback()
    deleted = true
    return route.fulfill({ status: 204 })
  })

  page.once('dialog', (dialog) => dialog.accept())

  await gotoAuthenticated('/deployments')
  await page.getByRole('button', { name: 'Actions' }).click()
  await page.getByRole('menuitem', { name: 'Delete' }).click()

  await expect(page.getByText('No deployments yet')).toBeVisible()
})

test('dismissing the delete confirmation keeps the deployment', async ({ page, gotoAuthenticated }) => {
  await page.route('**/api/v1/deployments', (route) => {
    if (route.request().method() !== 'GET') return route.fallback()
    return route.fulfill({ json: [SAMPLE_DEPLOYMENT] })
  })

  page.once('dialog', (dialog) => dialog.dismiss())

  await gotoAuthenticated('/deployments')
  await page.getByRole('button', { name: 'Actions' }).click()
  await page.getByRole('menuitem', { name: 'Delete' }).click()

  await expect(page.getByText('test-agent-k8s').first()).toBeVisible()
})
