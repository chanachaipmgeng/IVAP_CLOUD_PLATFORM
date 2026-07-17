import { test, expect } from '@playwright/test';

const EMAIL = process.env.E2E_EMAIL ?? 'admin@acmemfg.com';
const PASSWORD = process.env.E2E_PASSWORD ?? 'password123';

test.describe('Pipelines CRUD Flow', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.locator('input[type="email"]').fill(EMAIL);
    await page.locator('input[type="password"]').fill(PASSWORD);
    await page.locator('button[type="submit"]').click();
    await expect(page).toHaveURL(/\/app(\/|$)/, { timeout: 15_000 });
  });

  test('should list pipelines', async ({ page }) => {
    await page.goto('/app/pipelines');
    
    // Ensure the list renders
    await expect(page.locator('h1').filter({ hasText: /Pipelines/i })).toBeVisible({ timeout: 10_000 });
    
    // There should be a table, grid, or empty state
    const tableOrGrid = page.locator('table, app-data-table, .pipeline-card, app-empty-state');
    await expect(tableOrGrid.first()).toBeVisible();
  });

  test('should open create pipeline modal/page', async ({ page }) => {
    await page.goto('/app/pipelines');
    
    const addButton = page.locator('button').filter({ hasText: /Add|Create|New/i }).first();
    if (await addButton.count() > 0) {
      await addButton.click();
      const form = page.locator('form');
      await expect(form).toBeVisible({ timeout: 5000 });
    }
  });
});
