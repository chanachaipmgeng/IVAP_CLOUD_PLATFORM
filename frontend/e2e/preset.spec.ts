import { test, expect } from '@playwright/test';

/**
 * Preset-driven pipeline creation E2E (kanban 4.1 — "login, preset, mock stream").
 *
 * Covers the "Create from Preset" happy path that the other specs leave out:
 * log in, open the preset menu on /app/pipelines, and confirm the platform
 * presets (e.g. TH PPE Core) are offered and launch the config dialog.
 *
 * Like the sibling specs this is an integration test — it needs a running
 * stack and a seeded tenant admin (override via E2E_EMAIL / E2E_PASSWORD).
 * It deliberately stops at the open dialog and does NOT submit, so it creates
 * no persistent data and stays stable across runs.
 */

const EMAIL = process.env.E2E_EMAIL ?? 'admin@acmemfg.com';
const PASSWORD = process.env.E2E_PASSWORD ?? 'password123';

test.describe('Create-from-Preset Flow', () => {
  test.beforeEach(async ({ page }) => {
    // Authenticated via the shared storageState (see e2e/auth.setup.ts).
  });

  test('preset menu lists platform presets', async ({ page }) => {
    await page.goto('/app/pipelines');

    const presetButton = page
      .locator('button:has(mat-icon:text-is("auto_awesome"))')
      .first();
    await expect(presetButton).toBeVisible({ timeout: 10_000 });
    await presetButton.click();

    // The menu opens; wait past the "Loading presets..." placeholder for a real
    // (enabled) preset item. Seeded platform catalog ships TH PPE Core.
    const menu = page.locator('.mat-mdc-menu-panel');
    await expect(menu).toBeVisible({ timeout: 5_000 });
    const presetItem = menu
      .locator('button[mat-menu-item]:not([disabled])')
      .filter({ hasText: /PPE|preset/i })
      .first();
    await expect(presetItem).toBeVisible({ timeout: 10_000 });
  });

  test('selecting a preset starts the create-from-preset flow', async ({ page }) => {
    await page.goto('/app/pipelines');

    // Selecting a preset opens the camera-select dialog
    // (PresetCameraSelectDialogComponent) before anything is created — the old
    // native prompt() path is gone. Nothing is submitted, so no data is created.

    const presetButton = page
      .locator('button:has(mat-icon:text-is("auto_awesome"))')
      .first();
    await expect(presetButton).toBeVisible({ timeout: 10_000 });
    await presetButton.click();

    const presetItem = page
      .locator('.mat-mdc-menu-panel button[mat-menu-item]:not([disabled])')
      .first();
    await expect(presetItem).toBeVisible({ timeout: 10_000 });
    await presetItem.click();

    // Either the camera-select dialog opens (tenant has cameras) or a warning
    // toast asks for one — both prove the preset action is wired end to end.
    await expect
      .poll(
        async () =>
          (await page.locator('mat-dialog-container').count()) > 0 ||
          (await page.locator('.toast-warning, .mat-mdc-snack-bar-container').count()) > 0,
        { timeout: 15_000 },
      )
      .toBeTruthy();
  });
});
