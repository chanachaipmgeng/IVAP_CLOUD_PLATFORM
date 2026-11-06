import { test, expect } from '@playwright/test';

const EMAIL = process.env.E2E_EMAIL ?? 'admin@acmemfg.com';
const PASSWORD = process.env.E2E_PASSWORD ?? 'password123';

async function loginAsTenantAdmin(page: import('@playwright/test').Page): Promise<void> {
  // Authenticated via the shared storageState (see e2e/auth.setup.ts).
}

/** Open a mat-select and pick its first enabled option.
 * Options come from an API fetch, so under a fully-parallel suite run the panel
 * can open before the list has arrived — and Material renders an *empty* panel
 * that never fills. Reopening the select re-renders it against the (now loaded)
 * options, so retry rather than just waiting longer. */
async function selectFirstMatOption(
  page: import('@playwright/test').Page,
  select: import('@playwright/test').Locator,
): Promise<void> {
  const option = page.locator('.cdk-overlay-container mat-option:not([disabled])').first();
  for (let attempt = 0; attempt < 3; attempt++) {
    await select.click();
    try {
      await expect(option).toBeVisible({ timeout: 8_000 });
      await option.click();
      return;
    } catch {
      // Dismiss the select panel by clicking its own backdrop. NOT Escape —
      // that bubbles to the surrounding mat-dialog and closes the whole wizard.
      await page.locator('.cdk-overlay-backdrop').last().click({ force: true });
      await expect(option).toBeHidden();
    }
  }
  throw new Error('mat-select never rendered a selectable option');
}

test.describe('Pipelines CRUD Flow', () => {
  test.beforeEach(async ({ page }) => {
    await loginAsTenantAdmin(page);
  });

  test('should list pipelines', async ({ page }) => {
    await page.goto('/app/pipelines');

    // Language-agnostic: the list page renders its shared page header.
    await expect(page.locator('app-page-header h1').first()).toBeVisible({ timeout: 10_000 });

    const tableOrGrid = page.locator('table, app-data-table, .pipeline-card, app-empty-state');
    await expect(tableOrGrid.first()).toBeVisible();
  });

  test('should open create pipeline dialog', async ({ page }) => {
    await page.goto('/app/pipelines');

    await page.getByTestId('pipeline-add-btn').click();

    const dialog = page.locator('mat-dialog-container');
    // The pipeline dialog is lazy-loaded — allow for chunk fetch under parallel load.
    await expect(dialog).toBeVisible({ timeout: 15_000 });
    await expect(dialog.locator('form')).toBeVisible();
    await expect(dialog.locator('app-pipeline-stream-step')).toBeVisible();
  });

  test('create dialog wizard navigates refactored steps without saving', async ({ page }) => {
    // Lazy chunk + two API-backed selects + retries: the default 30s is tight
    // when the whole suite runs in parallel.
    test.setTimeout(90_000);
    await page.goto('/app/pipelines');
    await page.getByTestId('pipeline-add-btn').click();

    const dialog = page.locator('mat-dialog-container');
    // The pipeline dialog is lazy-loaded — allow for chunk fetch under parallel load.
    await expect(dialog).toBeVisible({ timeout: 15_000 });

    // Language-agnostic: assert on structure (pill count, active index, step
    // components) rather than English step titles — the UI ships Thai + English.
    const stepNav = dialog.locator('.pd-step-nav');
    const pills = stepNav.locator('.pd-step-pill');
    await expect(pills).toHaveCount(3);
    await expect(pills.nth(0)).toHaveClass(/active/);
    await expect(dialog.locator('app-pipeline-stream-step')).toBeVisible();

    // Step 1 needs a camera + model before the wizard will advance.
    await selectFirstMatOption(page, dialog.locator('mat-select[formcontrolname="camera_id"]'));
    await selectFirstMatOption(page, dialog.locator('mat-select[formcontrolname="model_id"]'));

    // Navigate via the step pills (they call goToStep) instead of a
    // translated "Next" label.
    await pills.nth(1).click();
    await expect(pills.nth(1)).toHaveClass(/active/);
    await expect(dialog.locator('app-pipeline-cascade-step')).toBeVisible();

    await pills.nth(2).click();
    await expect(pills.nth(2)).toHaveClass(/active/);
    await expect(dialog.locator('app-pipeline-advanced-step')).toBeVisible();
    await expect(dialog.locator('app-decision-flow').first()).toBeVisible();

    // Close without saving (Escape — no translated button text involved).
    await page.keyboard.press('Escape');
    await expect(dialog).not.toBeVisible();
  });
});
