import { test, expect } from '@playwright/test';

// Exercises the login page itself → must start unauthenticated (the suite-wide
// storageState from auth.setup.ts would redirect straight into the app).
test.use({ storageState: { cookies: [], origins: [] } });


/**
 * Onboarding welcome wizard smoke — a fresh browser context (no
 * `ivap_welcome_seen` flag) must auto-open the wizard on the dashboard and
 * walk through its three slides. Guards the @if control-flow conversion of
 * the wizard template (2026-07-20) and the auto-open behaviour itself.
 */

const EMAIL = process.env.E2E_EMAIL ?? 'admin@acmemfg.com';
const PASSWORD = process.env.E2E_PASSWORD ?? 'password123';

test('welcome wizard auto-opens once and walks its slides', async ({ page }) => {
  await page.goto('/login');
  await page.locator('input[type="email"]').fill(EMAIL);
  await page.locator('input[type="password"]').fill(PASSWORD);
  await page.locator('button[type="submit"]').click();
  await expect(page).toHaveURL(/\/app(\/|$)/, { timeout: 15_000 });

  const wizard = page.locator('app-welcome-wizard');
  await expect(wizard).toBeVisible({ timeout: 10_000 });

  // Slide 1 → 2 → 3 via Next; Back returns; Get Started closes.
  await expect(wizard.getByText('Welcome to IVAP')).toBeVisible();
  await wizard.getByRole('button', { name: 'Next' }).click();
  await expect(wizard.getByText('Connect Cameras')).toBeVisible();
  await wizard.getByRole('button', { name: 'Back' }).click();
  await expect(wizard.getByText('Welcome to IVAP')).toBeVisible();
  await wizard.getByRole('button', { name: 'Next' }).click();
  await wizard.getByRole('button', { name: 'Next' }).click();
  await wizard.getByRole('button', { name: 'Get Started' }).click();
  await expect(wizard).toBeHidden({ timeout: 5_000 });

  // Dismissal persists — a reload must not reopen it.
  await page.reload();
  await expect(page.locator('app-welcome-wizard')).toBeHidden({ timeout: 10_000 });
});
