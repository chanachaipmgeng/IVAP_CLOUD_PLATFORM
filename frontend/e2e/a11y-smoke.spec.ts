import { test, expect } from '@playwright/test';

/**
 * Accessibility smoke — guards the two WCAG regressions fixed in the a11y audit:
 *   - 3.1.1 Language of Page: <html lang> must match the rendered language. The
 *     UI defaults to Thai, so lang must be "th" (App syncs it on boot/switch).
 *   - 1.3.1 heading structure: exactly one <h1> per page (the page title). The
 *     nav brand/tenant name used to be a second <h1>.
 * Structural, language-agnostic — no dependency on visible copy.
 */

test.describe('accessibility smoke', () => {
  // The login page runs unauthenticated.
  test.describe('login', () => {
    test.use({ storageState: { cookies: [], origins: [] } });

    test('html lang is th and there is a single h1', async ({ page }) => {
      await page.addInitScript(() => localStorage.setItem('ivap_welcome_seen', '1'));
      await page.goto('/login');
      await expect(page.locator('input[type="email"]')).toBeVisible();
      await expect(page.locator('html')).toHaveAttribute('lang', 'th');
      await expect(page.locator('h1')).toHaveCount(1);
    });
  });

  // Authenticated shell pages reuse the suite storageState.
  for (const path of ['/app/dashboard', '/app/live']) {
    test(`single h1 + lang on ${path}`, async ({ page }) => {
      await page.addInitScript(() => localStorage.setItem('ivap_welcome_seen', '1'));
      await page.goto(path);
      // Wait for the page shell + title to render, then assert structure.
      await expect(page.locator('h1').first()).toBeVisible({ timeout: 15_000 });
      // The nav brand is no longer an <h1>, so only the page title remains.
      await expect(page.locator('h1')).toHaveCount(1);
      await expect(page.locator('html')).toHaveAttribute('lang', 'th');
    });
  }
});
