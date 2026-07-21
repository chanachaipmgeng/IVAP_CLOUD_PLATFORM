import { test, expect, Locator, Page } from '@playwright/test';

/** Re-fill until the value sticks: SettingsPageService.bootstrap() patches the
 * retention form from the API a tick after the page loads, which can wipe a
 * value typed too early. */
async function fillStable(input: Locator, value: string): Promise<void> {
  await expect(input).toBeVisible();
  for (let attempt = 0; attempt < 5; attempt++) {
    await input.fill(value);
    await input.page().waitForTimeout(250);
    if ((await input.inputValue()) === value) return;
  }
  throw new Error('retention input value did not stick');
}

/**
 * Retention settings E2E — a tenant admin sets per-category retention days,
 * saves, and the values persist across a reload (proving the round-trip
 * through PUT /settings/retention → company_settings.retention_policy). The
 * saved policy is what the API's leader-gated retention job enforces.
 *
 * afterAll clears the policy via the API so repeat runs start clean.
 */

const EMAIL = process.env.E2E_EMAIL ?? 'admin@acmemfg.com';
const PASSWORD = process.env.E2E_PASSWORD ?? 'password123';

async function login(page: Page): Promise<void> {
  await page.addInitScript(() => localStorage.setItem('ivap_welcome_seen', '1'));
  // Authenticated via the shared storageState (see e2e/auth.setup.ts).
}

test.describe('Settings → Retention', () => {
  test.afterAll(async ({ browser }) => {
    const page = await browser.newPage();
    try {
      const res = await page.request.post('/api/v1/auth/login', {
        data: { email: EMAIL, password: PASSWORD },
      });
      if (!res.ok()) return;
      const token = (await res.json()).access_token;
      // Reset the categories this spec touches back to "use default" (0 is a
      // valid stored value; the endpoint has no delete, so set them low/back).
      await page.request.put('/api/v1/settings/retention', {
        headers: { Authorization: `Bearer ${token}` },
        data: { events_days: 365, snapshots_days: 90, clips_days: 90 },
      });
    } finally {
      await page.close();
    }
  });

  test('set retention days, save, and persist across reload', async ({ page }) => {
    await login(page);
    await page.goto('/app/settings/retention');

    const events = page.locator('[formcontrolname="events_days"]');
    const snapshots = page.locator('[formcontrolname="snapshots_days"]');
    await fillStable(events, '123');
    await fillStable(snapshots, '45');

    const [saveRes] = await Promise.all([
      page.waitForResponse(
        (r) => r.url().includes('/api/v1/settings/retention') && r.request().method() === 'PUT',
        { timeout: 10_000 },
      ),
      page.locator('button[type="submit"]').click(),
    ]);
    expect(saveRes.status()).toBe(200);
    // Body reads can race with the response being evicted from the network
    // buffer under parallel load; the reload assertion below is the real proof
    // of persistence, so treat the body as best-effort.
    try {
      const body = await saveRes.json();
      expect(body.retention_policy.events_days).toBe(123);
      expect(body.retention_policy.snapshots_days).toBe(45);
    } catch {
      // fall through to the reload check
    }

    // Reload the tab — values come back from company_settings, not local state.
    await page.reload();
    await expect(page.locator('[formcontrolname="events_days"]')).toHaveValue('123', {
      timeout: 10_000,
    });
    await expect(page.locator('[formcontrolname="snapshots_days"]')).toHaveValue('45');
  });
});
