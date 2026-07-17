/**
 * Automated UI audit — layout overlap, overflow, disabled CTAs, empty states, console errors.
 *
 * Usage:
 *   node ui-audit.mjs
 *   IVAP_BASE_URL=http://localhost:4200 node ui-audit.mjs
 *
 * Output: docs/ui-audit-report.json + docs/ui-audit-report.md
 */

import { chromium } from 'playwright';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, '../..');
const OUT_JSON = path.join(REPO_ROOT, 'docs/ui-audit-report.json');
const OUT_MD = path.join(REPO_ROOT, 'docs/ui-audit-report.md');

const BASE_URL = (process.env.IVAP_BASE_URL || 'http://localhost:4200').replace(/\/$/, '');
const API_URL = (process.env.IVAP_API_URL || 'http://localhost:8000/api/v1').replace(/\/$/, '');
const TENANT_EMAIL = process.env.IVAP_TENANT_EMAIL || 'admin@acmemfg.com';
const TENANT_PASSWORD = process.env.IVAP_TENANT_PASSWORD || 'password123';
const VIEWPORT = {
  width: Number(process.env.IVAP_VIEWPORT_WIDTH || 1440),
  height: Number(process.env.IVAP_VIEWPORT_HEIGHT || 900),
};
const WAIT_MS = Number(process.env.IVAP_WAIT_MS || 2200);

/** P0/P1 tenant routes + auth + settings sub-routes */
const ROUTES = [
  { id: 'login', path: '/login', auth: false, priority: 'P0' },
  { id: 'dashboard', path: '/app/dashboard', priority: 'P1' },
  { id: 'analytics', path: '/app/analytics', priority: 'P2' },
  { id: 'events', path: '/app/events', priority: 'P0' },
  { id: 'live-overview', path: '/app/live/overview', priority: 'P0' },
  { id: 'live-wall', path: '/app/live/wall', priority: 'P2' },
  { id: 'playback', path: '/app/live/playback', priority: 'P2' },
  { id: 'face-monitor', path: '/app/face-monitor', priority: 'P2' },
  { id: 'cameras-list', path: '/app/cameras/list', priority: 'P0' },
  { id: 'cameras-health', path: '/app/cameras/health', priority: 'P1' },
  { id: 'pipelines', path: '/app/pipelines', priority: 'P0' },
  { id: 'locations', path: '/app/locations', priority: 'P0' },
  { id: 'algorithms', path: '/app/algorithms', priority: 'P1' },
  { id: 'ai-models', path: '/app/ai-models', priority: 'P1' },
  { id: 'users', path: '/app/users', priority: 'P1' },
  { id: 'company', path: '/app/company', priority: 'P1' },
  { id: 'ai-studio-playground', path: '/app/ai-studio/playground', priority: 'P2' },
  { id: 'ai-studio-datasets', path: '/app/ai-studio/datasets', priority: 'P2' },
  { id: 'ai-studio-training', path: '/app/ai-studio/training', priority: 'P2' },
  { id: 'settings-notifications', path: '/app/settings/notifications', priority: 'P0' },
  { id: 'settings-ai', path: '/app/settings/ai', priority: 'P1' },
  { id: 'settings-security', path: '/app/settings/security', priority: 'P2' },
  { id: 'settings-retention', path: '/app/settings/retention', priority: 'P1' },
  { id: 'settings-enterprise', path: '/app/settings/enterprise', priority: 'P2' },
  { id: 'settings-api-keys', path: '/app/settings/api-keys', priority: 'P2' },
  { id: 'settings-integration', path: '/app/settings/integration', priority: 'P2' },
];

const SUPER_ROUTES = [
  { id: 'superadmin-companies', path: '/superadmin/companies', priority: 'P0' },
  { id: 'superadmin-users', path: '/superadmin/users', priority: 'P1' },
  { id: 'superadmin-models', path: '/superadmin/models', priority: 'P0' },
  { id: 'superadmin-observability', path: '/superadmin/observability', priority: 'P1' },
  { id: 'superadmin-audit', path: '/superadmin/audit-logs', priority: 'P1' },
  { id: 'superadmin-flags', path: '/superadmin/feature-flags', priority: 'P2' },
];

async function apiLogin(email, password) {
  const res = await fetch(`${API_URL}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) throw new Error(`Login ${email} → ${res.status}`);
  const data = await res.json();
  return data.access_token;
}

async function resolveDynamic(token) {
  const out = [];
  try {
    const pipes = await fetch(`${API_URL}/pipelines?limit=1`, {
      headers: { Authorization: `Bearer ${token}` },
    }).then((r) => r.json());
    const pid = pipes.items?.[0]?.id;
    if (pid) out.push({ id: 'live-stream', path: `/app/live/${pid}`, priority: 'P0' });
  } catch { /* skip */ }
  try {
    const locs = await fetch(`${API_URL}/locations`, {
      headers: { Authorization: `Bearer ${token}` },
    }).then((r) => r.json());
    const loc = Array.isArray(locs) ? locs[0] : locs.items?.[0];
    if (loc?.id) out.push({ id: 'emap', path: `/app/locations/${loc.id}/map`, priority: 'P2' });
  } catch { /* skip */ }
  return out;
}

async function createContext(browser, token) {
  const context = await browser.newContext({
    viewport: VIEWPORT,
    locale: 'th-TH',
    colorScheme: 'dark',
  });
  if (token) {
    await context.addInitScript((t) => {
      localStorage.setItem('access_token', t);
      localStorage.setItem('lang', 'th');
      localStorage.setItem('ivap_welcome_seen', '1');
      localStorage.setItem('ivap_setup_checklist_dismissed', '1');
    }, token);
  }
  return context;
}

async function settle(page) {
  await page.waitForLoadState('domcontentloaded').catch(() => {});
  await page.waitForTimeout(WAIT_MS);
  await page.locator('app-skeleton-loader').first().waitFor({ state: 'hidden', timeout: 12000 }).catch(() => {});
  await page.waitForTimeout(400);
}

/** Run checks in page context */
async function auditDom(page) {
  return page.evaluate(() => {
    const issues = [];
    const add = (severity, type, detail, selector) => {
      issues.push({ severity, type, detail, selector: selector || null });
    };

    const doc = document.documentElement;
    if (doc.scrollWidth > doc.clientWidth + 4) {
      add('warn', 'overflow-x', `horizontal scroll ${doc.scrollWidth}px > viewport ${doc.clientWidth}px`);
    }

    // Toolbar / filter row cramped (fields touching viewport edge)
    document.querySelectorAll('.ivap-filter-toolbar, .ivap-page-toolbar').forEach((bar) => {
      const rect = bar.getBoundingClientRect();
      const fields = bar.querySelectorAll('mat-form-field, .mat-mdc-form-field');
      fields.forEach((f) => {
        const r = f.getBoundingClientRect();
        if (r.right > doc.clientWidth - 2) {
          add('warn', 'toolbar-overflow', 'filter field clips right edge', f.className?.slice(0, 80));
        }
        if (r.width < 80 && fields.length > 2) {
          add('info', 'toolbar-cramped', `narrow field ${Math.round(r.width)}px wide`);
        }
      });
    });

    // Visible disabled primary actions (exclude dialogs)
    document.querySelectorAll('button').forEach((btn) => {
      if (btn.disabled && btn.closest('mat-dialog-container, .mat-mdc-dialog-container')) return;
      const isPrimary =
        btn.classList.contains('mat-mdc-unelevated-button') ||
        btn.getAttribute('color') === 'primary' ||
        btn.classList.contains('mat-flat-button');
      const label = (btn.textContent || btn.getAttribute('aria-label') || '').trim();
      if (isPrimary && label && !/ยกเลิก|cancel|close|ปิด/i.test(label)) {
        add('info', 'disabled-cta', label.slice(0, 70), btn.tagName);
      }
    });

    // Empty / error states in main
    const main = document.querySelector('main, .ivap-app-shell, [role="main"]') || document.body;
    const mainText = (main.innerText || '').replace(/\s+/g, ' ').trim();
    if (mainText.length < 40 && !document.querySelector('mat-spinner, app-skeleton-loader')) {
      add('warn', 'empty-content', `main text very short (${mainText.length} chars)`);
    }
    if (/403|forbidden|ไม่มีสิทธิ|access denied/i.test(mainText)) {
      add('error', 'forbidden', 'permission denied visible on page');
    }
    const looksLikeServerError =
      /\bserver error\b/i.test(mainText) ||
      /\b(500|502|503|504)\b/.test(mainText) ||
      /เกิดข้อผิดพลาด/i.test(mainText);
    const isLoadFailedEmptyState = document.querySelector('app-empty-state') &&
      /โหลดไม่สำเร็จ|couldn't load|could not load/i.test(mainText);
    if (looksLikeServerError && !document.querySelector('form') && !isLoadFailedEmptyState) {
      const isHelpText = /docker compose|docker-compose|รันคำสั่ง|ตัวอย่างคำสั่ง/i.test(mainText);
      if (!isHelpText) {
        add('error', 'server-error', 'error page content');
      }
    }

    // Form fields without visible label (M3 standard)
    document.querySelectorAll('mat-form-field').forEach((ff) => {
      if (ff.closest('mat-paginator, .mat-mdc-paginator')) return;
      const hasLabel =
        ff.querySelector('mat-label, label') ||
        ff.getAttribute('aria-label') ||
        ff.querySelector('input, textarea, mat-select')?.getAttribute('aria-label');
      const input = ff.querySelector('input, textarea, mat-select');
      if (input && !hasLabel && !input.getAttribute('placeholder')) {
        add('warn', 'field-no-label', 'form field missing label/placeholder', ff.className?.slice(0, 60));
      }
    });

    // Table header overlap / zero height
    document.querySelectorAll('mat-table, .mat-mdc-table').forEach((tbl) => {
      const headers = tbl.querySelectorAll('th, .mat-mdc-header-cell');
      if (headers.length === 0) {
        add('warn', 'table-no-headers', 'table has no header cells');
      }
    });

    // Sidebar vs content overlap at desktop width
    const sidebar = document.querySelector('.app-sidebar');
    const content = document.querySelector('main, .ivap-app-shell > div:last-child');
    if (sidebar && content) {
      const sr = sidebar.getBoundingClientRect();
      const cr = content.getBoundingClientRect();
      if (sr.right > cr.left + 8 && window.innerWidth >= 768) {
        add('warn', 'sidebar-overlap', `sidebar right ${Math.round(sr.right)} > content left ${Math.round(cr.left)}`);
      }
    }

    // Buttons with zero size
    document.querySelectorAll('button, a.mat-mdc-button').forEach((el) => {
      if (el.closest('mat-paginator, .mat-mdc-paginator, #toast-container, mat-button-toggle, .mat-button-toggle')) return;
      const r = el.getBoundingClientRect();
      const visible = getComputedStyle(el).visibility !== 'hidden' && getComputedStyle(el).display !== 'none';
      if (visible && r.width > 0 && r.height > 0 && (r.width < 24 || r.height < 24)) {
        const label = el.getAttribute('aria-label') || el.textContent?.trim().slice(0, 30);
        add('warn', 'tiny-click-target', `${Math.round(r.width)}×${Math.round(r.height)}px — ${label}`);
      }
    });

    return issues;
  });
}

async function auditRoute(page, route, consoleErrors) {
  const url = `${BASE_URL}${route.path}`;
  const pageErrors = [];
  const onConsole = (msg) => {
    if (msg.type() === 'error') pageErrors.push(msg.text().slice(0, 200));
  };
  const onPageError = (err) => pageErrors.push(String(err.message).slice(0, 200));

  page.on('console', onConsole);
  page.on('pageerror', onPageError);

  let httpStatus = 0;
  let finalUrl = url;
  try {
    const res = await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 60000 });
    httpStatus = res?.status() ?? 0;
    finalUrl = page.url();
  } catch (err) {
    return {
      ...route,
      ok: false,
      error: err.message,
      issues: [{ severity: 'error', type: 'navigation', detail: err.message }],
      consoleErrors: pageErrors,
    };
  }

  if (finalUrl.includes('/login') && route.auth !== false) {
    return {
      ...route,
      ok: false,
      issues: [{ severity: 'error', type: 'auth-redirect', detail: 'redirected to login' }],
      consoleErrors: pageErrors,
    };
  }

  await settle(page);
  const domIssues = await auditDom(page);
  consoleErrors.push(...pageErrors.map((e) => ({ route: route.id, text: e })));

  const screenshotDir = path.join(REPO_ROOT, 'docs/ui-audit-screenshots');
  fs.mkdirSync(screenshotDir, { recursive: true });
  const shotPath = path.join(screenshotDir, `${route.id}.png`);
  await page.screenshot({ path: shotPath, fullPage: false }).catch(() => {});

  // Optional: open primary dialog on pipelines
  let dialogIssues = [];
  if (route.id === 'pipelines') {
    try {
      let addBtn = page.locator('[data-testid="pipeline-add-btn"]');
      if ((await addBtn.count()) === 0) {
        addBtn = page.locator('.page-header-actions button[color="primary"]').first();
      }
      await addBtn.waitFor({ state: 'visible', timeout: 8000 });
      await page.waitForFunction(() => {
        const btn =
          document.querySelector('[data-testid="pipeline-add-btn"]') ||
          document.querySelector('.page-header-actions button[color="primary"]');
        return btn instanceof HTMLButtonElement && !btn.disabled;
      }, { timeout: 15000 });
      await addBtn.click();
      const dlg = page.locator('mat-dialog-container, .mat-mdc-dialog-container').first();
      await dlg.waitFor({ state: 'visible', timeout: 5000 });
      dialogIssues = await page.evaluate(() => {
        const issues = [];
        const dlg = document.querySelector('mat-dialog-container, .mat-mdc-dialog-container');
        if (!dlg) {
          issues.push({ severity: 'warn', type: 'dialog-missing', detail: 'create pipeline button did not open dialog' });
          return issues;
        }
        const rect = dlg.getBoundingClientRect();
        if (rect.width > window.innerWidth) {
          issues.push({ severity: 'warn', type: 'dialog-overflow', detail: 'dialog wider than viewport' });
        }
        dlg.querySelectorAll('button[disabled]').forEach((btn) => {
          const t = btn.textContent?.trim();
          if (t && /ถัดไป|next|save|บันทึก|สร้าง/i.test(t)) {
            issues.push({ severity: 'info', type: 'dialog-disabled', detail: t.slice(0, 50) });
          }
        });
        return issues;
      });
      await page.keyboard.press('Escape').catch(() => {});
      await page.waitForTimeout(300);
    } catch (err) {
      dialogIssues = [{
        severity: 'warn',
        type: 'dialog-missing',
        detail: `create pipeline button did not open dialog: ${err.message}`,
      }];
    }
  }

  const allIssues = [...domIssues, ...dialogIssues];
  const severityRank = { error: 3, warn: 2, info: 1 };
  allIssues.sort((a, b) => (severityRank[b.severity] || 0) - (severityRank[a.severity] || 0));

  return {
    ...route,
    ok: !allIssues.some((i) => i.severity === 'error'),
    httpStatus,
    finalUrl,
    issueCount: allIssues.length,
    issues: allIssues,
    screenshot: path.relative(REPO_ROOT, shotPath),
  };
}

function renderMarkdown(report) {
  const lines = [
    '# รายงาน UI Audit (อัตโนมัติ)',
    '',
    `**วันที่:** ${new Date().toISOString().slice(0, 10)}`,
    `**Viewport:** ${VIEWPORT.width}×${VIEWPORT.height} · **Base:** ${BASE_URL}`,
    '',
    '## สรุป',
    '',
    `| หมวด | จำนวนหน้า | error | warn | info |`,
    `|------|-----------|-------|------|------|`,
  ];

  for (const batch of ['tenant', 'superadmin']) {
    const items = report.results.filter((r) => r.batch === batch);
    const errors = items.reduce((n, r) => n + r.issues.filter((i) => i.severity === 'error').length, 0);
    const warns = items.reduce((n, r) => n + r.issues.filter((i) => i.severity === 'warn').length, 0);
    const infos = items.reduce((n, r) => n + r.issues.filter((i) => i.severity === 'info').length, 0);
    lines.push(`| ${batch} | ${items.length} | ${errors} | ${warns} | ${infos} |`);
  }

  lines.push('', '## หน้าที่ควรปรับ (เรียงตามความรุนแรง)', '');

  const sorted = [...report.results].sort((a, b) => {
    const score = (r) => {
      const iss = r.issues || [];
      return iss.filter((i) => i.severity === 'error').length * 100 +
        iss.filter((i) => i.severity === 'warn').length * 10 +
        iss.filter((i) => i.severity === 'info').length;
    };
    return score(b) - score(a);
  });

  for (const r of sorted) {
    if (!r.issues?.length) continue;
    const p0 = r.priority === 'P0' ? ' **P0**' : '';
    lines.push(`### ${r.id}${p0} — \`${r.path}\``);
    if (r.screenshot) lines.push(`![${r.id}](${r.screenshot.replace(/\\/g, '/')})`, '');
    for (const i of r.issues) {
      lines.push(`- **${i.severity}** \`${i.type}\`: ${i.detail}`);
    }
    lines.push('');
  }

  lines.push('## หน้าที่ไม่พบปัญหา (automated checks)', '');
  for (const r of sorted) {
    if (!r.issues?.length) lines.push(`- ${r.id} (\`${r.path}\`)`);
  }

  return lines.join('\n');
}

async function main() {
  console.log('IVAP UI audit');
  console.log(`  ${BASE_URL}  viewport ${VIEWPORT.width}×${VIEWPORT.height}`);

  const tenantToken = await apiLogin(TENANT_EMAIL, TENANT_PASSWORD);
  let superToken;
  try {
    superToken = await apiLogin('admin@ivap.io', 'password123');
  } catch {
    console.warn('Superadmin login skipped');
  }

  const dynamic = await resolveDynamic(tenantToken);
  const tenantRoutes = [
    ...ROUTES.filter((r) => r.auth !== false),
    ...dynamic,
  ];

  const browser = await chromium.launch({ headless: true });
  const results = [];
  const consoleErrors = [];

  // Login page without token
  {
    const ctx = await createContext(browser, null);
    const page = await ctx.newPage();
    results.push({ ...(await auditRoute(page, { id: 'login', path: '/login', auth: false, priority: 'P0' }, consoleErrors)), batch: 'auth' });
    await ctx.close();
  }

  // Tenant batch
  const ctx = await createContext(browser, tenantToken);
  const page = await ctx.newPage();
  for (const route of tenantRoutes) {
    console.log(`Audit: ${route.id}`);
    results.push({ ...(await auditRoute(page, route, consoleErrors)), batch: 'tenant' });
  }
  await ctx.close();

  // Superadmin batch
  if (superToken) {
    const sctx = await createContext(browser, superToken);
    const spage = await sctx.newPage();
    for (const route of SUPER_ROUTES) {
      console.log(`Audit: ${route.id}`);
      results.push({ ...(await auditRoute(spage, route, consoleErrors)), batch: 'superadmin' });
    }
    await sctx.close();
  }

  await browser.close();

  const report = {
    generatedAt: new Date().toISOString(),
    baseUrl: BASE_URL,
    viewport: VIEWPORT,
    results,
    consoleErrorCount: consoleErrors.length,
  };

  fs.writeFileSync(OUT_JSON, JSON.stringify(report, null, 2));
  fs.writeFileSync(OUT_MD, renderMarkdown(report));
  console.log(`\nWrote ${OUT_MD}`);
  console.log(`Wrote ${OUT_JSON}`);

  const problemPages = results.filter((r) => r.issues?.some((i) => ['error', 'warn'].includes(i.severity)));
  console.log(`Pages with error/warn: ${problemPages.length}/${results.length}`);
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
