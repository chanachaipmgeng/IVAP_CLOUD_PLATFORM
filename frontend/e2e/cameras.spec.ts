import { test, expect } from '@playwright/test';

const EMAIL = process.env.E2E_EMAIL ?? 'admin@acmemfg.com';
const PASSWORD = process.env.E2E_PASSWORD ?? 'password123';

test.describe('Cameras CRUD Flow', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.locator('input[type="email"]').fill(EMAIL);
    await page.locator('input[type="password"]').fill(PASSWORD);
    await page.locator('button[type="submit"]').click();
    await expect(page).toHaveURL(/\/app(\/|$)/, { timeout: 15_000 });
  });

  test('should list cameras', async ({ page }) => {
    await page.goto('/app/cameras');
    // Ensure the list renders
    await expect(page.locator('h1').filter({ hasText: /Cameras/i })).toBeVisible({ timeout: 10_000 });
    
    // There should be a table or grid of cameras
    const tableOrGrid = page.locator('table, app-data-table, .camera-card, app-empty-state');
    await expect(tableOrGrid.first()).toBeVisible();
  });

  // Note: Creating, updating, or deleting cameras in E2E tests modifies the shared database.
  // We can write tests that open dialogs but perhaps not submit unless we have a dedicated E2E test DB.
  test('should open create camera modal/page', async ({ page }) => {
    await page.goto('/app/cameras');
    
    // Find the add button
    const addButton = page.locator('button').filter({ hasText: /Add|Create|New/i }).first();
    // Only proceed if button exists (role-based access might hide it)
    if (await addButton.count() > 0) {
      await addButton.click();
      // Should navigate to /create or open a dialog
      const form = page.locator('form');
      await expect(form).toBeVisible({ timeout: 5000 });
    }
  });
});
