import { test, expect } from './fixtures/auth'

/**
 * "Discover" step of the PRD user workflow (section 2.4) — browsing the
 * Agent Catalog. Runs against the backend's dev-mode local catalog fixture
 * (backend/tests/fixtures/catalog.yaml, wired up in playwright.config.ts),
 * which has exactly two agents: "Test Helm Agent" (labels: test) and
 * "Test K8s Agent" (labels: test, k8s).
 */

test('catalog page loads with both fixture agents visible', async ({ page, gotoAuthenticated }) => {
  await gotoAuthenticated('/catalog')

  await expect(page.getByRole('heading', { name: 'Agent Catalog' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Test Helm Agent', level: 3 })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Test K8s Agent', level: 3 })).toBeVisible()
})

test('search filters the catalog by name', async ({ page, gotoAuthenticated }) => {
  await gotoAuthenticated('/catalog')

  await page.getByPlaceholder('Search agents...').fill('Helm')

  await expect(page.getByRole('heading', { name: 'Test Helm Agent', level: 3 })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Test K8s Agent', level: 3 })).not.toBeVisible()
})

test('label chip filters the catalog', async ({ page, gotoAuthenticated }) => {
  await gotoAuthenticated('/catalog')

  await page.getByRole('button', { name: 'k8s', exact: true }).click()

  await expect(page.getByRole('heading', { name: 'Test K8s Agent', level: 3 })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Test Helm Agent', level: 3 })).not.toBeVisible()

  // Clicking "All" resets the filter.
  await page.getByRole('button', { name: 'All', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Test Helm Agent', level: 3 })).toBeVisible()
})

test('search with no matches shows an empty state', async ({ page, gotoAuthenticated }) => {
  await gotoAuthenticated('/catalog')

  await page.getByPlaceholder('Search agents...').fill('no-such-agent-exists')

  await expect(page.getByText('No agents match your search')).toBeVisible()
})
