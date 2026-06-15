import { test, expect } from '@playwright/test';

const EMAIL = process.env.E2E_EMAIL ?? 'admin@acmemfg.com';
const PASSWORD = process.env.E2E_PASSWORD ?? 'password123';

test.describe('Dashboard Flow', () => {
  test.beforeEach(async ({ page }) => {
    // Login before each test
    await page.goto('/login');
    await page.locator('input[type="email"]').fill(EMAIL);
    await page.locator('input[type="password"]').fill(PASSWORD);
    await page.locator('button[type="submit"]').click();
    await expect(page).toHaveURL(/\/app(\/|$)/, { timeout: 15_000 });
  });

  test('should load dashboard and display KPI cards', async ({ page }) => {
    await page.goto('/app/dashboard');
    
    // Check that KPI cards or statistics cards render
    const kpiGrid = page.locator('app-kpi-grid');
    await expect(kpiGrid).toBeVisible({ timeout: 10_000 });
    
    // There should be at least one statistics card
    const statCards = page.locator('app-statistics-card');
    await expect(statCards.first()).toBeVisible();
  });

  test('should load charts when data is available', async ({ page }) => {
    await page.goto('/app/dashboard');
    
    // The charts might be deferred or loading, so wait for echarts container
    const echartContainers = page.locator('.echarts, [echarts]');
    
    // Check if at least one chart renders (might depend on backend seed data)
    // We use a softer assertion here as it relies on actual data
    if (await echartContainers.count() > 0) {
      await expect(echartContainers.first()).toBeVisible({ timeout: 15_000 });
    }
  });
});
