import { test, expect, Locator, Page } from '@playwright/test';

/**
 * Core business flow E2E (enterprise checklist P1):
 *
 *   login → create location → create camera → camera offered in the
 *   pipeline wizard → seeded events render + detail opens → cleanup.
 *
 * Unlike the sibling smoke specs this DOES create data through the UI —
 * every object carries a unique `E2E <runId>` name and is deleted through
 * the API in afterAll, so repeated runs stay clean even on the shared dev DB.
 *
 * Selectors are language-agnostic (formControlName / URLs / icon names /
 * input types) so the spec passes whether the UI is in Thai or English.
 */

const EMAIL = process.env.E2E_EMAIL ?? 'admin@acmemfg.com';
const PASSWORD = process.env.E2E_PASSWORD ?? 'password123';

const runId = `${Date.now().toString(36)}${Math.floor(Math.random() * 1e4)}`;
const LOCATION_NAME = `E2E Zone ${runId}`;
const CAMERA_NAME = `E2E Cam ${runId}`;

async function login(page: Page): Promise<void> {
  // Fresh browser contexts trigger the onboarding welcome wizard on the
  // dashboard; its dialog overlays the page and hijacks generic
  // mat-dialog-container selectors. Mark it seen before the app boots.
  await page.addInitScript(() => localStorage.setItem('ivap_welcome_seen', '1'));
  await page.goto('/login');
  await page.locator('input[type="email"]').fill(EMAIL);
  await page.locator('input[type="password"]').fill(PASSWORD);
  await page.locator('button[type="submit"]').click();
  await expect(page).toHaveURL(/\/app(\/|$)/, { timeout: 15_000 });
}

/** Fill that survives the dialog's form initialisation: in the zoneless app a
 * value typed during the open animation can be wiped when the reactive form
 * initialises a tick later. Re-fill until the value sticks. */
async function fillStable(input: Locator, value: string): Promise<void> {
  await expect(input).toBeVisible();
  for (let attempt = 0; attempt < 4; attempt++) {
    await input.fill(value);
    await input.page().waitForTimeout(200);
    if ((await input.inputValue()) === value) return;
  }
  throw new Error(`input value did not stick after 4 attempts`);
}

async function apiToken(page: Page): Promise<string> {
  const res = await page.request.post('/api/v1/auth/login', {
    data: { email: EMAIL, password: PASSWORD },
  });
  if (!res.ok()) return '';
  return (await res.json()).access_token ?? '';
}

test.describe.serial('Business flow: login → location → camera → pipeline → events', () => {
  test.afterAll(async ({ browser }) => {
    // API cleanup — remove anything this run created, even after a mid-flow failure.
    const page = await browser.newPage();
    try {
      const token = await apiToken(page);
      if (!token) return;
      const headers = { Authorization: `Bearer ${token}` };

      const cams = await page.request.get('/api/v1/cameras', { headers });
      if (cams.ok()) {
        const items = (await cams.json()).items ?? [];
        for (const cam of items) {
          if (typeof cam.name === 'string' && cam.name.includes(runId)) {
            await page.request.delete(`/api/v1/cameras/${cam.id}`, { headers });
          }
        }
      }
      const locs = await page.request.get('/api/v1/locations', { headers });
      if (locs.ok()) {
        for (const loc of await locs.json()) {
          if (typeof loc.name === 'string' && loc.name.includes(runId)) {
            await page.request.delete(`/api/v1/locations/${loc.id}`, { headers });
          }
        }
      }
    } finally {
      await page.close();
    }
  });

  test('operator can build camera infrastructure and reach events', async ({ page }) => {
    await login(page);

    // ── 1. Create a location ────────────────────────────────────────────
    await page.goto('/app/locations');
    await page
      .locator('button:has(mat-icon:text-is("add_location"))')
      .first()
      .click();
    const locationDialog = page.locator('mat-dialog-container', {
      has: page.locator('[formcontrolname="name"]'),
    });
    await expect(locationDialog).toBeVisible({ timeout: 5_000 });
    await fillStable(locationDialog.locator('[formcontrolname="name"]'), LOCATION_NAME);
    // Save is the primary (mat-flat-button color="primary") action in the
    // dialog footer; Cancel is stroked and carries no color attribute. Wait for
    // the create call itself so a mis-click (backdrop/animation) fails loudly
    // here instead of three assertions later.
    const saveButton = locationDialog.locator('button[color="primary"]').last();
    await expect(saveButton).toBeEnabled();
    const [createLocationRes] = await Promise.all([
      page.waitForResponse(
        (r) => r.url().includes('/api/v1/locations') && r.request().method() === 'POST',
        { timeout: 10_000 },
      ),
      saveButton.click(),
    ]);
    expect(createLocationRes.status()).toBe(201);
    await expect(locationDialog).toBeHidden({ timeout: 10_000 });
    await expect(page.getByText(LOCATION_NAME).first()).toBeVisible({ timeout: 10_000 });

    // ── 2. Create a camera ──────────────────────────────────────────────
    await page.goto('/app/cameras');
    // Header "add camera" button is the first enabled primary action.
    await page
      .locator('button[color="primary"]:not([disabled])')
      .filter({ has: page.locator('mat-icon') })
      .first()
      .click();
    const cameraDialog = page.locator('mat-dialog-container', {
      has: page.locator('[formcontrolname="stream_url"]'),
    });
    await expect(cameraDialog).toBeVisible({ timeout: 5_000 });
    await fillStable(cameraDialog.locator('[formcontrolname="name"]'), CAMERA_NAME);
    await fillStable(
      cameraDialog.locator('[formcontrolname="stream_url"]'),
      `rtsp://e2e.invalid/${runId}`,
    );
    const cameraSave = cameraDialog.locator('button[color="primary"]').last();
    await expect(cameraSave).toBeEnabled();
    const [createCameraRes] = await Promise.all([
      page.waitForResponse(
        (r) => r.url().includes('/api/v1/cameras') && r.request().method() === 'POST',
        { timeout: 10_000 },
      ),
      cameraSave.click(),
    ]);
    expect(createCameraRes.status()).toBe(201);
    await expect(cameraDialog).toBeHidden({ timeout: 10_000 });
    await expect(page.getByText(CAMERA_NAME).first()).toBeVisible({ timeout: 10_000 });

    // ── 3. The new camera is selectable when creating a pipeline ────────
    await page.goto('/app/pipelines');
    await page.locator('[data-testid="pipeline-add-btn"]').first().click();
    const pipelineDialog = page.locator('mat-dialog-container');
    await expect(pipelineDialog).toBeVisible({ timeout: 5_000 });
    await pipelineDialog.locator('mat-select[formcontrolname="camera_id"]').click();
    await expect(
      page.locator('mat-option').filter({ hasText: CAMERA_NAME }).first(),
    ).toBeVisible({ timeout: 10_000 });
    await page.keyboard.press('Escape'); // close the select
    await page.keyboard.press('Escape'); // close the wizard (no pipeline created)

    // ── 4. Seeded events render and a detail view opens ────────────────
    await page.goto('/app/events');
    // Default layout is cards; flip to the table view (language-agnostic
    // toggle by its material icon) where each row carries an open_in_new
    // detail button and the virtual-scroll table renders.
    await page.locator('button:has(mat-icon:text-is("table_rows"))').first().click();
    // The table body sits in a @defer (on viewport) block below the fold —
    // scroll down so it instantiates before asserting on it.
    await page.mouse.wheel(0, 3000);
    const viewport = page.locator('cdk-virtual-scroll-viewport');
    await expect(viewport.first()).toBeVisible({ timeout: 15_000 });

    const detailButton = page
      .locator('button:has(mat-icon:text-is("open_in_new"))')
      .first();
    await expect(detailButton).toBeVisible({ timeout: 15_000 });
    await detailButton.click();
    // Detail opens as a dialog (or dedicated view) showing the event payload.
    await expect(
      page.locator('mat-dialog-container, app-event-detail-view').first(),
    ).toBeVisible({ timeout: 10_000 });
  });
});
