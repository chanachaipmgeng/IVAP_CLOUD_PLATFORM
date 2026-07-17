import { test, expect } from '@playwright/test';

const EMAIL = process.env.E2E_EMAIL ?? 'admin@acmemfg.com';
const PASSWORD = process.env.E2E_PASSWORD ?? 'password123';

async function loginAsTenantAdmin(page: import('@playwright/test').Page): Promise<void> {
  await page.goto('/login');
  await page.locator('input[type="email"]').fill(EMAIL);
  await page.locator('input[type="password"]').fill(PASSWORD);
  await page.locator('button[type="submit"]').click();
  await expect(page).toHaveURL(/\/app(\/|$)/, { timeout: 15_000 });
}

async function selectFirstMatOption(page: import('@playwright/test').Page): Promise<void> {
  const option = page.locator('.cdk-overlay-container mat-option:not([disabled])').first();
  await expect(option).toBeVisible({ timeout: 5_000 });
  await option.click();
}

test.describe('Pipelines CRUD Flow', () => {
  test.beforeEach(async ({ page }) => {
    await loginAsTenantAdmin(page);
  });

  test('should list pipelines', async ({ page }) => {
    await page.goto('/app/pipelines');

    await expect(page.locator('h1').filter({ hasText: /Pipelines/i })).toBeVisible({ timeout: 10_000 });

    const tableOrGrid = page.locator('table, app-data-table, .pipeline-card, app-empty-state');
    await expect(tableOrGrid.first()).toBeVisible();
  });

  test('should open create pipeline dialog', async ({ page }) => {
    await page.goto('/app/pipelines');

    await page.getByTestId('pipeline-add-btn').click();

    const dialog = page.locator('mat-dialog-container');
    await expect(dialog).toBeVisible({ timeout: 5_000 });
    await expect(dialog.locator('form')).toBeVisible();
    await expect(dialog.locator('app-pipeline-stream-step')).toBeVisible();
  });

  test('create dialog wizard navigates refactored steps without saving', async ({ page }) => {
    await page.goto('/app/pipelines');
    await page.getByTestId('pipeline-add-btn').click();

    const dialog = page.locator('mat-dialog-container');
    await expect(dialog).toBeVisible({ timeout: 5_000 });

    const stepNav = dialog.locator('.pd-step-nav');
    await expect(stepNav.locator('.pd-step-pill')).toHaveCount(3);
    await expect(stepNav.locator('.pd-step-pill.active')).toContainText(/Stream/i);

    await dialog.locator('mat-select[formcontrolname="camera_id"]').click();
    await selectFirstMatOption(page);
    await dialog.locator('mat-select[formcontrolname="model_id"]').click();
    await selectFirstMatOption(page);

    await dialog.getByRole('button', { name: /^Next$/i }).click();
    await expect(stepNav.locator('.pd-step-pill.active')).toContainText(/Detection/i);
    await expect(dialog.locator('app-pipeline-cascade-step')).toBeVisible();

    await dialog.getByRole('button', { name: /^Next$/i }).click();
    await expect(stepNav.locator('.pd-step-pill.active')).toContainText(/ROI/i);
    await expect(dialog.locator('app-pipeline-advanced-step')).toBeVisible();
    await expect(dialog.locator('app-decision-flow')).toBeVisible();

    await dialog.getByRole('button', { name: /Cancel/i }).click();
    await expect(dialog).not.toBeVisible();
  });
});
