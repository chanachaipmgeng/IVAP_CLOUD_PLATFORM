/**
 * Capture Product Hub screenshots (Playwright).
 *
 * Prerequisites:
 *   - Frontend at IVAP_BASE_URL (default http://localhost:4200)
 *   - API at IVAP_API_URL (default http://localhost:8000/api/v1)
 *   - Seed data (admin@acmemfg.com / password123)
 *
 * Usage:
 *   npm run capture
 *   IVAP_BASE_URL=http://localhost:4200 node capture.mjs
 *   IVAP_CONTENT_ONLY=0 node capture.mjs   # include sidebar + header (full app shell)
 *   IVAP_THEME=light node capture.mjs      # light mode (default: dark)
 *   IVAP_CAPTURE_ONLY=id1,id2 node capture.mjs  # capture subset only
 *   IVAP_SKIP_SUPER=1 node capture.mjs
 */

import { chromium } from 'playwright';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, '../..');
const OUT_DIR = path.join(REPO_ROOT, 'docs/product-hub/screenshots');

const BASE_URL = (process.env.IVAP_BASE_URL || 'http://localhost:4200').replace(/\/$/, '');
const API_URL = (process.env.IVAP_API_URL || 'http://localhost:8000/api/v1').replace(/\/$/, '');
const TENANT_EMAIL = process.env.IVAP_TENANT_EMAIL || 'admin@acmemfg.com';
const TENANT_PASSWORD = process.env.IVAP_TENANT_PASSWORD || 'password123';
const SUPER_EMAIL = process.env.IVAP_SUPER_EMAIL || 'admin@ivap.io';
const SUPER_PASSWORD = process.env.IVAP_SUPER_PASSWORD || 'password123';
const VIEWPORT = {
  width: Number(process.env.IVAP_VIEWPORT_WIDTH || 1440),
  height: Number(process.env.IVAP_VIEWPORT_HEIGHT || 900),
};
const WAIT_MS = Number(process.env.IVAP_WAIT_MS || 2800);
const SKIP_SUPER = process.env.IVAP_SKIP_SUPER === '1';
/** When true (default), tenant/superadmin shots use #main-content (no sidebar/header). Set IVAP_CONTENT_ONLY=0 for full app shell. */
const CONTENT_ONLY = process.env.IVAP_CONTENT_ONLY !== '0';
const THEME = (process.env.IVAP_THEME || 'dark').toLowerCase() === 'light' ? 'light' : 'dark';
/** Comma-separated screen ids to capture only (e.g. IVAP_CAPTURE_ONLY=ai-studio-dataset-detail,ai-studio-training-detail) */
const CAPTURE_ONLY = new Set(
  (process.env.IVAP_CAPTURE_ONLY || '')
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean),
);

function filterScreens(screens) {
  if (!CAPTURE_ONLY.size) return screens;
  return screens.filter((s) => CAPTURE_ONLY.has(s.id));
}

const PUBLIC_SCREENS = [
  { id: 'landing', path: '/', fullPage: true },
  { id: 'login', path: '/login', expectLogin: true },
  { id: 'register', path: '/register', expectPath: '/register' },
  { id: 'forgot-password', path: '/forgot-password', expectPath: '/forgot-password' },
  // Transient redirect page — skip automated capture (see docs/screens/sso-complete.md)
];

const TENANT_SCREENS = [
  { id: 'dashboard', path: '/app/dashboard' },
  { id: 'analytics', path: '/app/analytics' },
  { id: 'events', path: '/app/events' },
  // Command Center hub (Map | Wall). Legacy /app/live/overview|/wall redirect here.
  { id: 'command-center', path: '/app/command-center/map' },
  { id: 'live-wall', path: '/app/command-center/wall' },
  { id: 'playback', path: '/app/live/playback' },
  { id: 'live-stream', dynamic: 'pipeline' },
  { id: 'face-monitor', path: '/app/face-monitor' },
  { id: 'cameras-list', path: '/app/cameras/list' },
  { id: 'cameras-health', path: '/app/cameras/health' },
  { id: 'pipelines', path: '/app/pipelines' },
  { id: 'locations', path: '/app/locations' },
  { id: 'emap', dynamic: 'emap' },
  { id: 'algorithms', path: '/app/algorithms' },
  { id: 'ai-models', path: '/app/ai-models' },
  { id: 'users', path: '/app/users' },
  { id: 'face-enroll', dynamic: 'faceEnroll' },
  { id: 'company', path: '/app/company' },
  { id: 'camera-ingest', dynamic: 'browserIngest' },
  { id: 'ai-studio-playground', path: '/app/ai-studio/playground' },
  { id: 'ai-studio-datasets', path: '/app/ai-studio/datasets' },
  { id: 'ai-studio-dataset-detail', dynamic: 'datasetDetail' },
  { id: 'ai-studio-annotation-editor', dynamic: 'annotationEditor' },
  { id: 'ai-studio-training', path: '/app/ai-studio/training' },
  { id: 'ai-studio-training-detail', dynamic: 'trainingDetail' },
  { id: 'ai-studio-compare', path: '/app/ai-studio/compare' },
  { id: 'ai-studio-drift-alerts', path: '/app/ai-studio/drift-alerts' },
  { id: 'settings-notifications', path: '/app/settings/notifications' },
  { id: 'settings-ai', path: '/app/settings/ai' },
  { id: 'settings-security', path: '/app/settings/security' },
  { id: 'settings-retention', path: '/app/settings/retention' },
  { id: 'settings-worker', path: '/app/settings/worker' },
  { id: 'settings-api-keys', path: '/app/settings/api-keys' },
  { id: 'settings-data-exports', path: '/app/settings/data-exports' },
  { id: 'settings-delivery-logs', path: '/app/settings/delivery-logs' },
  { id: 'settings-integration', path: '/app/settings/integration' },
  { id: 'settings-enterprise', path: '/app/settings/enterprise' },
  { id: 'profile', path: '/app/profile' },
];

const ERROR_SCREENS = [
  { id: 'error-403', path: '/error/403' },
  { id: 'error-500', path: '/error/500' },
  { id: 'error-404', path: '/ivap-hub-capture-404-not-found' },
];

const SUPER_SCREENS = [
  { id: 'superadmin-companies', path: '/superadmin/companies' },
  { id: 'superadmin-users', path: '/superadmin/users' },
  { id: 'superadmin-models', path: '/superadmin/models' },
  { id: 'superadmin-observability', path: '/superadmin/observability' },
  { id: 'superadmin-logs', path: '/superadmin/logs' },
  { id: 'superadmin-audit', path: '/superadmin/audit-logs' },
  { id: 'superadmin-flags', path: '/superadmin/feature-flags' },
  { id: 'superadmin-docs', path: '/superadmin/docs/product-overview' },
];

async function apiLogin(email, password) {
  const res = await fetch(`${API_URL}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`Login failed (${res.status}) ${email}: ${text.slice(0, 200)}`);
  }
  const data = await res.json();
  if (!data.access_token) throw new Error(`No access_token for ${email}`);
  return data.access_token;
}

async function apiGet(path, token) {
  const res = await fetch(`${API_URL}${path}`, {
    headers: { Authorization: `Bearer ${token}`, Accept: 'application/json' },
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`GET ${path} → ${res.status}: ${text.slice(0, 150)}`);
  }
  return res.json();
}

async function resolveDynamicPath(kind, token) {
  if (kind === 'pipeline') {
    const data = await apiGet('/pipelines?limit=1', token);
    const id = data.items?.[0]?.id;
    return id ? `/app/live/${id}` : null;
  }
  if (kind === 'emap') {
    const data = await apiGet('/locations', token);
    const loc = Array.isArray(data) ? data[0] : data.items?.[0];
    return loc?.id ? `/app/locations/${loc.id}/map` : null;
  }
  if (kind === 'faceEnroll') {
    const data = await apiGet('/users?limit=5', token);
    const items = data.items ?? data;
    const user = items?.find((u) => u.id) ?? items?.[0];
    return user?.id ? `/app/users/${user.id}/face` : null;
  }
  if (kind === 'browserIngest') {
    const data = await apiGet('/cameras?limit=50', token);
    const items = data.items ?? data;
    const cam = items?.find((c) => {
      const url = String(c.stream_url ?? '').trim().toLowerCase();
      return url.startsWith('browser://');
    });
    if (!cam?.stream_url) return null;
    const feedId = cam.stream_url.trim().slice('browser://'.length);
    return feedId ? `/app/cameras/ingest/${feedId}` : null;
  }
  if (kind === 'datasetDetail') {
    const data = await apiGet('/ai-studio/datasets', token);
    const items = Array.isArray(data) ? data : data.items ?? [];
    const ds = items.find((d) => d?.id) ?? items[0];
    return ds?.id ? `/app/ai-studio/datasets/${ds.id}` : null;
  }
  if (kind === 'annotationEditor') {
    const data = await apiGet('/ai-studio/datasets', token);
    const items = Array.isArray(data) ? data : data.items ?? [];
    for (const ds of items) {
      if (!ds?.id) continue;
      try {
        const detail = await apiGet(`/ai-studio/datasets/${ds.id}`, token);
        const images = detail.images;
        const count = Array.isArray(images)
          ? images.length
          : Number(detail.image_count ?? 0);
        if (count > 0) {
          return `/app/ai-studio/datasets/${ds.id}/annotate/0`;
        }
      } catch {
        /* try next dataset */
      }
    }
    return null;
  }
  if (kind === 'trainingDetail') {
    const data = await apiGet('/ai-studio/train', token);
    const items = Array.isArray(data) ? data : data.items ?? [];
    const job = items.find((j) => j?.id) ?? items[0];
    return job?.id ? `/app/ai-studio/training/${job.id}` : null;
  }
  return null;
}

async function checkApiReachable() {
  const healthUrl = API_URL.replace(/\/api\/v1$/, '') + '/health';
  try {
    const res = await fetch(healthUrl, { signal: AbortSignal.timeout(5000) });
    return res.ok;
  } catch {
    return false;
  }
}

async function checkFrontendReachable() {
  try {
    const res = await fetch(BASE_URL, { signal: AbortSignal.timeout(5000) });
    return res.ok;
  } catch {
    return false;
  }
}

function ensureOutDir() {
  fs.mkdirSync(OUT_DIR, { recursive: true });
}

async function createBrowserContext(browser, { token = null } = {}) {
  const context = await browser.newContext({
    viewport: VIEWPORT,
    deviceScaleFactor: 1,
    locale: 'th-TH',
    colorScheme: THEME,
  });
  await context.addInitScript(({ accessToken, theme }) => {
    if (accessToken) {
      localStorage.setItem('access_token', accessToken);
      localStorage.setItem('lang', 'th');
    }
    localStorage.setItem('ai_vision_theme', theme);
    localStorage.setItem('ivap_welcome_seen', '1');
    const root = document.documentElement;
    root.dataset.theme = theme;
    root.classList.remove('ivap-theme-dark', 'ivap-theme-light');
    root.classList.add(theme === 'light' ? 'ivap-theme-light' : 'ivap-theme-dark');
    root.style.colorScheme = theme;
  }, { accessToken: token, theme: THEME });
  return context;
}

async function createAuthenticatedContext(browser, token) {
  return createBrowserContext(browser, { token });
}

async function applyThemeOnPage(page) {
  await page.evaluate((theme) => {
    localStorage.setItem('ai_vision_theme', theme);
    localStorage.setItem('ivap_welcome_seen', '1');
    const root = document.documentElement;
    root.dataset.theme = theme;
    root.classList.remove('ivap-theme-dark', 'ivap-theme-light');
    root.classList.add(theme === 'light' ? 'ivap-theme-light' : 'ivap-theme-dark');
    root.style.colorScheme = theme === 'light' ? 'light' : 'dark';
  }, THEME);
  await page.waitForTimeout(250);
}

async function dismissOverlays(page) {
  await page.locator('.cdk-overlay-backdrop').click({ timeout: 800 }).catch(() => {});
  await page.keyboard.press('Escape').catch(() => {});
}

async function settlePage(page) {
  await page.waitForLoadState('domcontentloaded').catch(() => {});
  await page.waitForTimeout(WAIT_MS);
  const skeletons = page.locator('app-skeleton-loader');
  const count = await skeletons.count().catch(() => 0);
  if (count > 0) {
    await skeletons.first().waitFor({ state: 'hidden', timeout: 15000 }).catch(() => {});
    await page.waitForTimeout(800);
  }
  await applyThemeOnPage(page);
  await dismissOverlays(page);
  await page.locator('.toast-container, #toast-container').evaluateAll((els) => {
    els.forEach((el) => { el.style.display = 'none'; });
  }).catch(() => {});
}

function shouldCaptureContentOnly(urlPath, { fullPage = false } = {}) {
  if (!CONTENT_ONLY || fullPage) return false;
  return urlPath.startsWith('/app/') || urlPath.startsWith('/superadmin/');
}

async function takeScreenshot(page, outPath, urlPath, options = {}) {
  const { fullPage = false } = options;
  if (shouldCaptureContentOnly(urlPath, { fullPage })) {
    const main = page.locator('#main-content');
    if (await main.count() > 0) {
      await main.screenshot({ path: outPath, type: 'png' });
      return 'content';
    }
  }
  await page.screenshot({ path: outPath, type: 'png', fullPage });
  return fullPage ? 'full-page' : 'viewport';
}

async function captureScreen(page, id, urlPath, options = {}) {
  const { fullPage = false, expectLogin = false, expectPath = null } = options;
  const url = `${BASE_URL}${urlPath}`;
  console.log(`  → ${id}: ${urlPath}`);
  const response = await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 90000 });
  if (!response) {
    console.warn(`    ⚠ no response for ${id}`);
  } else if (response.status() >= 400) {
    console.warn(`    ⚠ HTTP ${response.status()} for ${id}`);
  }
  const finalUrl = page.url();
  const finalPath = new URL(finalUrl).pathname;
  if (!expectLogin && !expectPath && finalPath.includes('/login')) {
    console.warn(`    ⚠ redirected to login — skipped ${id}`);
    return false;
  }
  if (expectLogin && !finalPath.includes('/login')) {
    console.warn(`    ⚠ expected login page — got ${finalUrl}`);
  }
  if (expectPath && finalPath !== expectPath) {
    console.warn(`    ⚠ expected ${expectPath} — got ${finalPath}`);
  }
  await settlePage(page);
  const outPath = path.join(OUT_DIR, `${id}.png`);
  const mode = await takeScreenshot(page, outPath, urlPath, { fullPage });
  const modeLabel = mode === 'content' ? ' (content only)' : mode === 'full-page' ? ' (full page)' : '';
  console.log(`    ✓ ${path.relative(REPO_ROOT, outPath)}${modeLabel}`);
  return true;
}

async function runPublicBatch(browser) {
  console.log('\n=== Public screens (no auth) ===');
  const context = await createBrowserContext(browser);
  const page = await context.newPage();
  let ok = 0;
  let skip = 0;

  for (const screen of filterScreens(PUBLIC_SCREENS)) {
    try {
      if (await captureScreen(page, screen.id, screen.path, {
        fullPage: screen.fullPage,
        expectLogin: screen.expectLogin,
        expectPath: screen.expectPath,
      })) ok += 1;
      else skip += 1;
    } catch (err) {
      console.warn(`    ✗ ${screen.id}: ${err.message}`);
      skip += 1;
    }
  }

  await context.close();
  return { ok, skip };
}

async function runPublicBatchErrors(browser) {
  console.log('\n=== Error pages (no auth) ===');
  const context = await createBrowserContext(browser);
  const page = await context.newPage();
  let ok = 0;
  let skip = 0;

  for (const screen of filterScreens(ERROR_SCREENS)) {
    try {
      if (await captureScreen(page, screen.id, screen.path)) ok += 1;
      else skip += 1;
    } catch (err) {
      console.warn(`    ✗ ${screen.id}: ${err.message}`);
      skip += 1;
    }
  }

  await context.close();
  return { ok, skip };
}

async function runBatch(browser, label, token, screens, dynamicResolver) {
  console.log(`\n=== ${label} ===`);
  const context = await createAuthenticatedContext(browser, token);
  const page = await context.newPage();
  let ok = 0;
  let skip = 0;

  for (const screen of screens) {
    let urlPath = screen.path;
    if (screen.dynamic) {
      try {
        urlPath = await dynamicResolver(screen.dynamic, token);
      } catch (err) {
        console.warn(`    ⚠ ${screen.id}: resolve failed — ${err.message}`);
        skip += 1;
        continue;
      }
      if (!urlPath) {
        console.warn(`    ⚠ ${screen.id}: no data (skip)`);
        skip += 1;
        continue;
      }
    }
    try {
      if (await captureScreen(page, screen.id, urlPath, {
        fullPage: screen.fullPage,
        expectLogin: screen.expectLogin,
        expectPath: screen.expectPath,
      })) ok += 1;
      else skip += 1;
    } catch (err) {
      console.warn(`    ✗ ${screen.id}: ${err.message}`);
      skip += 1;
    }
  }

  await context.close();
  return { ok, skip };
}

async function main() {
  console.log('IVAP Product Hub — screenshot capture');
  console.log(`  Frontend: ${BASE_URL}`);
  console.log(`  API:      ${API_URL}`);
  console.log(`  Output:   ${OUT_DIR}`);
  console.log(`  Viewport: ${VIEWPORT.width}×${VIEWPORT.height}`);
  console.log(`  Chrome:   ${CONTENT_ONLY ? 'hidden (#main-content)' : 'full app shell'}`);
  console.log(`  Theme:    ${THEME}`);

  ensureOutDir();

  const apiOk = await checkApiReachable();
  const feOk = await checkFrontendReachable();
  if (!apiOk) {
    console.error('\nAPI not reachable. Start backend (e.g. uvicorn :8000) or set IVAP_API_URL.');
    process.exit(1);
  }
  if (!feOk) {
    console.error('\nFrontend not reachable. Start ng serve :4200 or docker frontend, set IVAP_BASE_URL.');
    process.exit(1);
  }

  let tenantToken;
  let superToken;
  try {
    tenantToken = await apiLogin(TENANT_EMAIL, TENANT_PASSWORD);
    console.log(`\nTenant login OK: ${TENANT_EMAIL}`);
  } catch (err) {
    console.error(`\nTenant login failed: ${err.message}`);
    console.error('Run seed: python -m scripts.seed_mockup');
    process.exit(1);
  }

  if (!SKIP_SUPER) {
    try {
      superToken = await apiLogin(SUPER_EMAIL, SUPER_PASSWORD);
      console.log(`Superadmin login OK: ${SUPER_EMAIL}`);
    } catch (err) {
      console.warn(`Superadmin login skipped: ${err.message}`);
    }
  }

  const browser = await chromium.launch({ headless: true });

  if (CAPTURE_ONLY.size) {
    console.log(`  Only:     ${[...CAPTURE_ONLY].join(', ')}`);
  }

  const publicStats = await runPublicBatch(browser);

  const tenantStats = await runBatch(
    browser,
    'Tenant screens',
    tenantToken,
    filterScreens(TENANT_SCREENS),
    (kind, token) => resolveDynamicPath(kind, token),
  );

  const errorStats = await runPublicBatchErrors(browser);

  let superStats = { ok: 0, skip: 0 };
  if (superToken) {
    superStats = await runBatch(
      browser,
      'Superadmin screens',
      superToken,
      filterScreens(SUPER_SCREENS),
      async () => null,
    );
  }

  await browser.close();

  const totalOk = publicStats.ok + tenantStats.ok + errorStats.ok + superStats.ok;
  const totalSkip = publicStats.skip + tenantStats.skip + errorStats.skip + superStats.skip;
  console.log('\n--- Done ---');
  console.log(`Captured: ${totalOk}  Skipped: ${totalSkip}`);
  console.log(`Open: docs/product-hub/ivap-product-overview.html`);
  if (totalOk === 0) process.exit(1);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
