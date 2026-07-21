import { test, expect, Page } from '@playwright/test';

/**
 * Acknowledge-alarm E2E: an operator marks a pending event as handled from the
 * events list, and the backend records the status change (pending → handled).
 * This closes the loop on the event lifecycle that business-flow.spec only
 * reads (detection → list → detail); here we drive the operator action.
 *
 * Uses a seeded pending event (the worker is the only event producer, so the
 * test can't mint one over HTTP). afterAll bulk-deletes the handled event, so
 * on a freshly seeded stack the net effect is zero.
 */

const EMAIL = process.env.E2E_EMAIL ?? 'admin@acmemfg.com';
const PASSWORD = process.env.E2E_PASSWORD ?? 'password123';

let handledEventId: string | null = null;

async function apiToken(page: Page): Promise<string> {
  const res = await page.request.post('/api/v1/auth/login', {
    data: { email: EMAIL, password: PASSWORD },
  });
  if (!res.ok()) return '';
  return (await res.json()).access_token ?? '';
}

test.describe('Events → acknowledge (mark handled)', () => {
  test.afterAll(async ({ browser }) => {
    if (!handledEventId) return;
    const page = await browser.newPage();
    try {
      const token = await apiToken(page);
      if (!token) return;
      await page.request.post('/api/v1/events/bulk-delete', {
        headers: { Authorization: `Bearer ${token}` },
        data: { event_ids: [handledEventId] },
      });
    } finally {
      await page.close();
    }
  });

  test('operator marks a pending event as handled', async ({ page }) => {
    // Precondition: at least one pending event exists (seeded by the mockup).
    const token = await apiToken(page);
    expect(token).not.toBe('');
    const pendingRes = await page.request.get('/api/v1/events?status=pending&limit=1', {
      headers: { Authorization: `Bearer ${token}` },
    });
    expect(pendingRes.ok()).toBeTruthy();
    const pending = (await pendingRes.json()).items ?? [];
    test.skip(pending.length === 0, 'no seeded pending events to acknowledge');

    await page.addInitScript(() => localStorage.setItem('ivap_welcome_seen', '1'));
    // Authenticated via the shared storageState (see e2e/auth.setup.ts).

    await page.goto('/app/events');
    // Switch to the table view (language-agnostic icon toggle) and scroll so the
    // rows' @defer (on viewport) block instantiates — same pattern as
    // business-flow.spec. Each pending row then carries the "mark handled"
    // (check_circle) action.
    await page.locator('button:has(mat-icon:text-is("table_rows"))').first().click();
    await page.mouse.wheel(0, 3000);
    await expect(page.locator('cdk-virtual-scroll-viewport').first()).toBeVisible({
      timeout: 15_000,
    });

    const handleButton = page
      .locator('button:has(mat-icon:text-is("check_circle"))')
      .first();
    await expect(handleButton).toBeVisible({ timeout: 15_000 });

    // Click handle and capture the PUT /events/{id}/handle round-trip.
    const [handleRes] = await Promise.all([
      page.waitForResponse(
        (r) => /\/api\/v1\/events\/[^/]+\/handle$/.test(r.url()) && r.request().method() === 'PUT',
        { timeout: 10_000 },
      ),
      handleButton.click(),
    ]);
    expect(handleRes.status()).toBe(200);
    const body = await handleRes.json();
    expect(body.status).toBe('handled');
    handledEventId = body.id;

    // Backend truly persisted the transition — fetch the event fresh.
    const check = await page.request.get(`/api/v1/events/${handledEventId}`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    expect(check.ok()).toBeTruthy();
    expect((await check.json()).status).toBe('handled');
  });
});
