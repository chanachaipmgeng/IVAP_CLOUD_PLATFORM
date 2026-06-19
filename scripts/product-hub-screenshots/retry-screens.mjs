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
  return data.access_token;
}

async function capture(page, id, urlPath) {
  const url = `${BASE_URL}${urlPath}`;
  for (let attempt = 1; attempt <= 3; attempt++) {
    try {
      await page.goto(url, { waitUntil: 'load', timeout: 120000 });
      await page.waitForTimeout(WAIT_MS);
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
  const token = await login();
  const browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  await context.addInitScript(
    ({ accessToken }) => {
      localStorage.setItem('access_token', accessToken);
      localStorage.setItem('ivap-theme', 'dark');
      document.documentElement.classList.add('ivap-brand-motion');
      document.documentElement.dataset.theme = 'dark';
    },
    { accessToken: token },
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
