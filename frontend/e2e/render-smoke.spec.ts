import { test, expect } from '@playwright/test';

// Exercises the login page itself → must start unauthenticated (the suite-wide
// storageState from auth.setup.ts would redirect straight into the app).
test.use({ storageState: { cookies: [], origins: [] } });


/**
 * Production render smoke — runs against the built nginx artifact (no auth, the
 * /login page loads the full Angular bundle + CSP + fonts). Catches the two
 * regressions that shipped this session:
 *   1. Tailwind v4 @layer utilities not applying (e.g. broken by Angular
 *      `inlineCritical`) — collapses every layout.
 *   2. CSP blocking Material Icons / Google Fonts — icons vanish.
 * These mirror the exact checks used to diagnose them.
 */
test.describe('production render smoke (/login)', () => {
  test('app renders: Tailwind utilities apply, fonts load, no CSP/console errors', async ({
    page,
  }) => {
    const errors: string[] = [];
    page.on('console', (msg) => {
      if (msg.type() === 'error') errors.push(msg.text());
    });
    page.on('pageerror', (err) => errors.push(`pageerror: ${err.message}`));

    await page.goto('/login', { waitUntil: 'networkidle' });

    // 1. Tailwind utilities actually apply (probe a real utility combo).
    const tw = await page.evaluate(async () => {
      await (document as Document & { fonts: FontFaceSet }).fonts.ready;
      const el = document.createElement('div');
      el.className = 'flex w-64';
      document.body.appendChild(el);
      const cs = getComputedStyle(el);
      const out = { display: cs.display, width: cs.width };
      el.remove();
      return out;
    });
    expect(tw.display, 'Tailwind .flex must apply (display:flex)').toBe('flex');
    expect(tw.width, 'Tailwind .w-64 must apply (256px)').toBe('256px');

    // 2. Icon + body web fonts loaded (would fail if CSP blocked Google Fonts).
    const fonts = await page.evaluate(() => {
      const f = (document as Document & { fonts: FontFaceSet }).fonts;
      return {
        materialIcons: f.check('24px "Material Icons"'),
        inter: f.check('16px "Inter"'),
      };
    });
    expect(fonts.materialIcons, 'Material Icons font must load').toBe(true);
    expect(fonts.inter, 'Inter font must load').toBe(true);

    // 3. Login form rendered.
    await expect(page.locator('input[type="email"]')).toBeVisible();
    await expect(page.locator('input[type="password"]')).toBeVisible();
    await expect(page.locator('button[type="submit"]')).toBeVisible();

    // 4. No CSP violations. API network errors are expected in CI render-smoke:
    // nginx proxies /api to compose host `api`, which is stubbed to 127.0.0.1
    // (login still calls GET /system/features on init).
    const cspOrRefused = errors.filter(
      (e) => /content security policy|refused to/i.test(e),
    );
    expect(cspOrRefused, 'no CSP violations').toEqual([]);
    const unexpected = errors.filter(
      (e) => !/502 \(Bad Gateway\)|ERR_CONNECTION_REFUSED|net::ERR_/i.test(e),
    );
    expect(unexpected, 'no unexpected console/page errors during load').toEqual([]);
  });
});
