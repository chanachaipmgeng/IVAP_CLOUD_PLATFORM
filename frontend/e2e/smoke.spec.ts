import { test, expect } from '@playwright/test';

// Exercises the login page itself → must start unauthenticated (the suite-wide
// storageState from auth.setup.ts would redirect straight into the app).
test.use({ storageState: { cookies: [], origins: [] } });


/**
 * Smoke E2E: a real user can log in and reach the app shell, then open the
 * Live hub. Requires a running stack + a seeded tenant user supplied via
 * E2E_EMAIL / E2E_PASSWORD. Deeper assertions (switching a pipeline between
 * WS/WebRTC) need seeded pipeline data and can be layered on top later.
 */
const EMAIL = process.env.E2E_EMAIL ?? '';
const PASSWORD = process.env.E2E_PASSWORD ?? '';

test.skip(!EMAIL || !PASSWORD, 'Set E2E_EMAIL / E2E_PASSWORD to run the smoke test');

test('log in and reach the dashboard', async ({ page }) => {
  await page.goto('/login');
  await page.locator('input[type="email"]').fill(EMAIL);
  await page.locator('input[type="password"]').fill(PASSWORD);
  await page.locator('button[type="submit"]').click();

  // Lands inside the authenticated app shell.
  await expect(page).toHaveURL(/\/app(\/|$)/, { timeout: 15_000 });
});

test('open the Live hub', async ({ page }) => {
  await page.goto('/login');
  await page.locator('input[type="email"]').fill(EMAIL);
  await page.locator('input[type="password"]').fill(PASSWORD);
  await page.locator('button[type="submit"]').click();
  await expect(page).toHaveURL(/\/app(\/|$)/, { timeout: 15_000 });

  await page.goto('/app/live');
  // The Live hub renders its own chrome without throwing a hard error page.
  await expect(page.locator('body')).not.toContainText('NG0');
});
