import { test as setup, expect } from '@playwright/test';

/**
 * One-time authentication for the whole E2E run.
 *
 * The API rate-limits /auth/login to 5/min per IP (brute-force control), so a
 * fully-parallel suite where every spec logs in through the form trips 429s and
 * fails at the login step. Instead we authenticate ONCE here and every
 * app-facing spec reuses the saved storage state (see playwright.config.ts).
 *
 * Specs that exercise the login page itself (auth, welcome-wizard,
 * render-smoke, smoke) opt back out with an empty storageState.
 */

const EMAIL = process.env.E2E_EMAIL ?? 'admin@acmemfg.com';
const PASSWORD = process.env.E2E_PASSWORD ?? 'password123';

export const AUTH_STATE = 'e2e/.auth/tenant.json';

setup('authenticate tenant admin once', async ({ page }) => {
  // Onboarding wizard would otherwise overlay every authenticated spec.
  await page.addInitScript(() => localStorage.setItem('ivap_welcome_seen', '1'));
  await page.goto('/login');
  await page.locator('input[type="email"]').fill(EMAIL);
  await page.locator('input[type="password"]').fill(PASSWORD);
  // "Remember me" is required: TokenService writes to sessionStorage when it is
  // off, and Playwright's storageState only persists cookies + localStorage —
  // without this the saved state carries no token and every spec lands on /login.
  await page.locator('mat-checkbox input[type="checkbox"]').first().check();
  await page.locator('button[type="submit"]').click();
  await expect(page).toHaveURL(/\/app(\/|$)/, { timeout: 20_000 });

  await page.context().storageState({ path: AUTH_STATE });
  const state = await page.context().storageState();
  const keys = state.origins.flatMap((o) => o.localStorage.map((i) => i.name));
  expect(keys, 'access_token must be in localStorage for specs to reuse').toContain(
    'access_token',
  );
});
