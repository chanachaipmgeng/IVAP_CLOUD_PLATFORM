/** Retry specific Product Hub screenshots (Playwright). */
import { chromium } from 'playwright';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, '../..');
const OUT_DIR = path.join(REPO_ROOT, 'docs/product-hub/screenshots');
const BASE_URL = (process.env.IVAP_BASE_URL || 'http://localhost:4200').replace(/\/$/, '');
const API_URL = (process.env.IVAP_API_URL || 'http://localhost:8000/api/v1').replace(/\/$/, '');
const WAIT_MS = Number(process.env.IVAP_WAIT_MS || 5000);

const RETRY_IDS = (process.env.IVAP_RETRY_IDS || 'analytics,live-overview,face-monitor,profile')
  .split(',')
  .map((s) => s.trim())
  .filter(Boolean);

const PATHS = {
  analytics: '/app/analytics',
  'live-overview': '/app/live/overview',
  'face-monitor': '/app/face-monitor',
  profile: '/app/profile',
  locations: '/app/locations',
  pipelines: '/app/pipelines',
  'ai-studio-datasets': '/app/ai-studio/datasets',
  'settings-enterprise': '/app/settings/enterprise',
};

async function login() {
  const res = await fetch(`${API_URL}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email: 'admin@acmemfg.com', password: 'password123' }),
  });
  if (!res.ok) throw new Error(`Login failed: ${res.status}`);
  const data = await res.json();
  return { accessToken: data.access_token, refreshToken: data.refresh_token ?? null };
}

async function capture(page, id, urlPath) {
  const url = `${BASE_URL}${urlPath}`;
  for (let attempt = 1; attempt <= 3; attempt++) {
    try {
      await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 120000 });
      await page.waitForTimeout(WAIT_MS);
      const finalPath = new URL(page.url()).pathname;
      if (finalPath.includes('/login')) {
        console.warn(`✗ ${id} attempt ${attempt}: redirected to login`);
        await page.waitForTimeout(1500);
        continue;
      }
      const outPath = path.join(OUT_DIR, `${id}.png`);
      const main = page.locator('#main-content');
      if (await main.count()) {
        await main.screenshot({ path: outPath, type: 'png' });
      } else {
        await page.screenshot({ path: outPath, type: 'png' });
      }
      console.log(`✓ ${id} (attempt ${attempt})`);
      return true;
    } catch (err) {
      console.warn(`✗ ${id} attempt ${attempt}: ${err.message}`);
      await page.waitForTimeout(1500);
    }
  }
  return false;
}

async function main() {
  fs.mkdirSync(OUT_DIR, { recursive: true });
  const { accessToken, refreshToken } = await login();
  const theme = (process.env.IVAP_THEME || 'dark').toLowerCase() === 'light' ? 'light' : 'dark';
  const launchOpts = process.env.IVAP_CHROME_CHANNEL
    ? { channel: process.env.IVAP_CHROME_CHANNEL }
    : {};
  const browser = await chromium.launch(launchOpts);
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    locale: 'th-TH',
    colorScheme: theme,
  });
  await context.addInitScript(
    ({ accessToken: token, refreshToken: refresh, theme: th }) => {
      localStorage.setItem('access_token', token);
      if (refresh) localStorage.setItem('refresh_token', refresh);
      localStorage.setItem('lang', 'th');
      localStorage.setItem('ai_vision_theme', th);
      localStorage.setItem('ivap_welcome_seen', '1');
      const root = document.documentElement;
      root.dataset.theme = th;
      root.classList.remove('ivap-theme-dark', 'ivap-theme-light');
      root.classList.add(th === 'light' ? 'ivap-theme-light' : 'ivap-theme-dark');
      root.style.colorScheme = th;
      root.classList.add('ivap-brand-motion');
    },
    { accessToken, refreshToken, theme },
  );
  const page = await context.newPage();
  let ok = 0;
  for (const id of RETRY_IDS) {
    const urlPath = PATHS[id];
    if (!urlPath) {
      console.warn(`Unknown id: ${id}`);
      continue;
    }
    if (await capture(page, id, urlPath)) ok += 1;
  }
  await browser.close();
  console.log(`Done: ${ok}/${RETRY_IDS.length}`);
  process.exit(ok === RETRY_IDS.length ? 0 : 1);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
