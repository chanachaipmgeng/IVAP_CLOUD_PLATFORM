import { test, expect } from '@playwright/test';
import { assertPageChrome, expectNoCriticalA11y } from './a11y-helpers';

/**
 * Accessibility smoke — structural + axe-core (critical/serious only).
 *
 * Routes covered (top 5 tenant surfaces):
 *   login, dashboard, pipelines, events, settings
 *
 * Also keeps the WCAG regressions fixed earlier:
 *   - 3.1.1 Language of Page (`html lang`)
 *   - 1.3.1 single `<h1>` per page
 */

const AUTHED_ROUTES = [
  { path: '/app/dashboard', label: 'dashboard' },
  { path: '/app/pipelines', label: 'pipelines' },
  { path: '/app/events', label: 'events' },
  { path: '/app/settings', label: 'settings' },
] as const;

test.describe('accessibility smoke', () => {
  test.describe('login', () => {
    test.use({ storageState: { cookies: [], origins: [] } });

    test('html lang, single h1, no critical axe findings', async ({ page }) => {
      await page.addInitScript(() => localStorage.setItem('ivap_welcome_seen', '1'));
      await page.goto('/login');
      await expect(page.locator('input[type="email"]')).toBeVisible();
      await assertPageChrome(page);
      await expectNoCriticalA11y(page, 'login');
    });
  });

  for (const route of AUTHED_ROUTES) {
    test(`${route.label}: single h1 + lang + axe`, async ({ page }) => {
      await page.addInitScript(() => localStorage.setItem('ivap_welcome_seen', '1'));
      await page.goto(route.path);
      await assertPageChrome(page);
      await expectNoCriticalA11y(page, route.label);
    });
  }
});
