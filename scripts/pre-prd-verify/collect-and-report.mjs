/**
 * Collect local Docker pre-PRD verification results + generate HTML report.
 *
 * Usage (repo root):
 *   node scripts/pre-prd-verify/collect-and-report.mjs
 *   node scripts/pre-prd-verify/collect-and-report.mjs --skip-smoke
 *   node scripts/pre-prd-verify/collect-and-report.mjs --screenshots-only
 */
import { spawnSync } from 'child_process';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, '../..');
const OUT_DIR = path.join(REPO_ROOT, 'docs/pre-prd-verify');
const SHOTS_DIR = path.join(REPO_ROOT, 'docs/product-hub/screenshots');
const RESULTS_PATH = path.join(OUT_DIR, 'results.json');
const HTML_PATH = path.join(OUT_DIR, 'ivap-pre-prd-verify.html');

const API_BASE = (process.env.IVAP_API_BASE || 'http://localhost:8000').replace(/\/$/, '');
const FE_BASE = (process.env.IVAP_BASE_URL || 'http://localhost:4200').replace(/\/$/, '');
const skipSmoke = process.argv.includes('--skip-smoke');
const screenshotsOnly = process.argv.includes('--screenshots-only');

/** Screen ids expected from capture.mjs (keep in sync with scripts/product-hub-screenshots/capture.mjs) */
const EXPECTED_SCREEN_IDS = [
  'landing', 'login', 'register', 'forgot-password',
  'dashboard', 'analytics', 'events', 'command-center', 'live-wall', 'playback',
  'live-stream', 'face-monitor', 'cameras-list', 'cameras-health', 'pipelines',
  'locations', 'emap', 'algorithms', 'ai-models', 'users', 'face-enroll', 'company',
  'camera-ingest', 'ai-studio-playground', 'ai-studio-datasets', 'ai-studio-training',
  'ai-studio-drift-alerts', 'settings-notifications', 'settings-ai', 'settings-security',
  'settings-retention', 'settings-worker', 'settings-api-keys', 'settings-data-exports',
  'settings-delivery-logs', 'settings-integration', 'settings-enterprise', 'profile',
  'error-403', 'error-500', 'error-404',
  'superadmin-companies', 'superadmin-users', 'superadmin-models', 'superadmin-observability',
  'superadmin-logs', 'superadmin-audit', 'superadmin-flags', 'superadmin-docs',
];

const SCREEN_ROUTES = {
  landing: '/', login: '/login', register: '/register', 'forgot-password': '/forgot-password',
  dashboard: '/app/dashboard', analytics: '/app/analytics', events: '/app/events',
  'command-center': '/app/command-center/map', 'live-wall': '/app/command-center/wall',
  playback: '/app/live/playback', 'live-stream': '/app/live/:pipelineId',
  'face-monitor': '/app/face-monitor', 'cameras-list': '/app/cameras/list',
  'cameras-health': '/app/cameras/health', pipelines: '/app/pipelines',
  locations: '/app/locations', emap: '/app/locations/:id/map', algorithms: '/app/algorithms',
  'ai-models': '/app/ai-models', users: '/app/users', 'face-enroll': '/app/users/:id/face',
  company: '/app/company', 'camera-ingest': '/app/cameras/ingest/:feedId',
  'ai-studio-playground': '/app/ai-studio/playground',
  'ai-studio-datasets': '/app/ai-studio/datasets',
  'ai-studio-training': '/app/ai-studio/training',
  'ai-studio-drift-alerts': '/app/ai-studio/drift-alerts',
  'settings-notifications': '/app/settings/notifications',
  'settings-ai': '/app/settings/ai', 'settings-security': '/app/settings/security',
  'settings-retention': '/app/settings/retention', 'settings-worker': '/app/settings/worker',
  'settings-api-keys': '/app/settings/api-keys',
  'settings-data-exports': '/app/settings/data-exports',
  'settings-delivery-logs': '/app/settings/delivery-logs',
  'settings-integration': '/app/settings/integration',
  'settings-enterprise': '/app/settings/enterprise', profile: '/app/profile',
  'error-403': '/error/403', 'error-500': '/error/500', 'error-404': '/**',
  'superadmin-companies': '/superadmin/companies', 'superadmin-users': '/superadmin/users',
  'superadmin-models': '/superadmin/models',
  'superadmin-observability': '/superadmin/observability',
  'superadmin-logs': '/superadmin/logs', 'superadmin-audit': '/superadmin/audit-logs',
  'superadmin-flags': '/superadmin/feature-flags',
  'superadmin-docs': '/superadmin/docs/product-overview',
};

function run(cmd, args, opts = {}) {
  const r = spawnSync(cmd, args, {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    shell: process.platform === 'win32',
    maxBuffer: 20 * 1024 * 1024,
    ...opts,
  });
  return {
    ok: (r.status ?? 1) === 0,
    status: r.status,
    stdout: r.stdout || '',
    stderr: r.stderr || '',
  };
}

async function probe(url, timeoutMs = 5000) {
  const started = Date.now();
  try {
    const res = await fetch(url, { signal: AbortSignal.timeout(timeoutMs) });
    return {
      url,
      ok: res.ok,
      status: res.status,
      ms: Date.now() - started,
    };
  } catch (e) {
    return {
      url,
      ok: false,
      status: 0,
      ms: Date.now() - started,
      error: String(e.message || e),
    };
  }
}

function collectServices() {
  const r = run('docker', ['compose', 'ps', '--format', 'json']);
  if (!r.ok && !r.stdout.trim()) {
    return { ok: false, error: r.stderr || 'docker compose ps failed', services: [] };
  }
  const lines = r.stdout.trim().split(/\r?\n/).filter(Boolean);
  const services = [];
  for (const line of lines) {
    try {
      const row = JSON.parse(line);
      const health = (row.Health || '').toLowerCase();
      const state = (row.State || '').toLowerCase();
      const running = state === 'running';
      const healthyOk = !health || health === 'healthy';
      services.push({
        name: row.Name || row.Names,
        service: row.Service,
        state: row.State,
        status: row.Status,
        health: row.Health || null,
        ok: running && healthyOk,
      });
    } catch {
      /* ignore non-json line */
    }
  }
  return {
    ok: services.length > 0 && services.every((s) => s.ok),
    services,
  };
}

function execProbe(name, args) {
  const r = run('docker', ['compose', 'exec', '-T', ...args]);
  return { name, ok: r.ok, detail: (r.stdout || r.stderr || '').trim().slice(0, 200) };
}

async function collectProbes() {
  const http = await Promise.all([
    probe(`${API_BASE}/health`),
    probe(`${API_BASE}/readyz`),
    probe(`${API_BASE}/livez`),
    probe(`${API_BASE}/health/detailed`),
    probe(`${FE_BASE}/`),
    probe('http://localhost:9090/-/ready'),
  ]);
  const execs = [
    execProbe('postgres', ['postgres', 'pg_isready', '-U', 'ai_vision_user', '-d', 'ai_vision_db']),
    execProbe('redis', ['redis', 'redis-cli', 'ping']),
  ];
  return { http, execs, ok: http.slice(0, 5).every((p) => p.ok) && execs.every((e) => e.ok) };
}

function runSmoke() {
  if (skipSmoke) {
    return { skipped: true, ok: true, output: 'skipped via --skip-smoke' };
  }
  console.log('Running smoke_go_live --ppe-flow ...');
  const r = run('docker', [
    'compose', 'exec', '-T', 'api',
    'python', '-m', 'scripts.smoke_go_live',
    '--url', 'http://localhost:8000', '--ppe-flow',
  ]);
  const output = (r.stdout + '\n' + r.stderr).trim();
  const passed = /ALL TESTS PASSED/i.test(output) && r.ok;
  return { skipped: false, ok: passed, exitCode: r.status, output: output.slice(-4000) };
}

function collectScreenshots() {
  const present = [];
  const missing = [];
  for (const id of EXPECTED_SCREEN_IDS) {
    const fp = path.join(SHOTS_DIR, `${id}.png`);
    if (fs.existsSync(fp) && fs.statSync(fp).size > 0) {
      present.push(id);
    } else {
      missing.push(id);
    }
  }
  return {
    expected: EXPECTED_SCREEN_IDS.length,
    present: present.length,
    missing,
    ok: missing.length === 0,
    shots: present.map((id) => ({
      id,
      route: SCREEN_ROUTES[id] || '',
      file: `../product-hub/screenshots/${id}.png`,
    })),
  };
}

function escapeHtml(s) {
  return String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function badge(ok, label) {
  const cls = ok ? 'pass' : 'fail';
  return `<span class="badge ${cls}">${escapeHtml(label)}</span>`;
}

function generateHtml(results) {
  const overall = results.summary.ok;
  const svcRows = (results.services?.services || [])
    .map(
      (s) => `<tr class="${s.ok ? 'ok' : 'bad'}">
      <td>${escapeHtml(s.service || '')}</td>
      <td>${escapeHtml(s.name || '')}</td>
      <td>${escapeHtml(s.status || s.state || '')}</td>
      <td>${escapeHtml(s.health || '—')}</td>
      <td>${s.ok ? 'PASS' : 'FAIL'}</td>
    </tr>`,
    )
    .join('\n');

  const probeRows = [
    ...(results.probes?.http || []).map(
      (p) => `<tr class="${p.ok ? 'ok' : 'bad'}">
      <td>HTTP</td><td>${escapeHtml(p.url)}</td>
      <td>${p.status}</td><td>${p.ms} ms</td><td>${p.ok ? 'PASS' : 'FAIL'}</td>
    </tr>`,
    ),
    ...(results.probes?.execs || []).map(
      (e) => `<tr class="${e.ok ? 'ok' : 'bad'}">
      <td>exec</td><td>${escapeHtml(e.name)}</td>
      <td>—</td><td>—</td><td>${e.ok ? 'PASS' : 'FAIL'}</td>
    </tr>`,
    ),
  ].join('\n');

  const shotCards = (results.screenshots?.shots || [])
    .map(
      (s) => `<figure class="shot">
      <a href="${escapeHtml(s.file)}" target="_blank" rel="noopener">
        <img src="${escapeHtml(s.file)}" alt="${escapeHtml(s.id)}" loading="lazy" />
      </a>
      <figcaption><strong>${escapeHtml(s.id)}</strong><br/><code>${escapeHtml(s.route)}</code></figcaption>
    </figure>`,
    )
    .join('\n');

  const missing = (results.screenshots?.missing || [])
    .map((id) => `<li><code>${escapeHtml(id)}</code></li>`)
    .join('\n');

  return `<!DOCTYPE html>
<html lang="th">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>IVAP Pre-PRD Local Verify</title>
  <style>
    :root {
      --bg: #0f1419; --panel: #1a222c; --text: #e8eef4; --muted: #9aa8b5;
      --pass: #3dd68c; --fail: #f07178; --line: #2a3542; --amber: #f0a500;
    }
    * { box-sizing: border-box; }
    body { margin: 0; font-family: "Segoe UI", system-ui, sans-serif; background: var(--bg); color: var(--text); line-height: 1.45; }
    header { padding: 1.5rem 2rem; border-bottom: 1px solid var(--line); background: var(--panel); }
    header h1 { margin: 0 0 0.35rem; font-size: 1.45rem; }
    header p { margin: 0; color: var(--muted); }
    main { padding: 1.25rem 2rem 3rem; max-width: 1280px; margin: 0 auto; }
    section { margin: 1.75rem 0; padding: 1.1rem 1.25rem; background: var(--panel); border: 1px solid var(--line); border-radius: 8px; }
    h2 { margin: 0 0 0.75rem; font-size: 1.1rem; }
    .badge { display: inline-block; padding: 0.15rem 0.55rem; border-radius: 999px; font-size: 0.8rem; font-weight: 600; }
    .badge.pass { background: color-mix(in srgb, var(--pass) 22%, transparent); color: var(--pass); }
    .badge.fail { background: color-mix(in srgb, var(--fail) 22%, transparent); color: var(--fail); }
    .summary { display: flex; flex-wrap: wrap; gap: 0.75rem; align-items: center; }
    table { width: 100%; border-collapse: collapse; font-size: 0.9rem; }
    th, td { text-align: left; padding: 0.45rem 0.55rem; border-bottom: 1px solid var(--line); vertical-align: top; }
    th { color: var(--muted); font-weight: 600; }
    tr.bad td { color: var(--fail); }
    .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 0.85rem; }
    .shot { margin: 0; background: #0b1015; border: 1px solid var(--line); border-radius: 6px; overflow: hidden; }
    .shot img { display: block; width: 100%; height: 140px; object-fit: cover; background: #000; }
    .shot figcaption { padding: 0.5rem 0.6rem; font-size: 0.8rem; color: var(--muted); }
    .shot strong { color: var(--text); }
    code { font-family: ui-monospace, Consolas, monospace; font-size: 0.82em; }
    pre { overflow: auto; background: #0b1015; padding: 0.75rem; border-radius: 6px; font-size: 0.78rem; color: var(--muted); max-height: 280px; }
    ul.manual { margin: 0; padding-left: 1.2rem; }
    a { color: var(--amber); }
    .meta { color: var(--muted); font-size: 0.85rem; }
  </style>
</head>
<body>
  <header>
    <h1>IVAP Pre-PRD Local Verify</h1>
    <p>ตรวจ Docker โลคัล + smoke PPE + ความครบของ snapshot หน้าจอก่อนขึ้น production</p>
    <p class="meta">Generated: ${escapeHtml(results.generatedAt)} · FE ${escapeHtml(FE_BASE)} · API ${escapeHtml(API_BASE)}</p>
  </header>
  <main>
    <section>
      <h2>Summary</h2>
      <div class="summary">
        ${badge(overall, overall ? 'OVERALL PASS' : 'OVERALL FAIL')}
        ${badge(results.services?.ok, results.services?.ok ? 'Containers OK' : 'Containers FAIL')}
        ${badge(results.probes?.ok, results.probes?.ok ? 'Probes OK' : 'Probes FAIL')}
        ${badge(results.smoke?.ok, results.smoke?.skipped ? 'Smoke skipped' : results.smoke?.ok ? 'Smoke PASS' : 'Smoke FAIL')}
        ${badge(results.screenshots?.ok, `Screens ${results.screenshots?.present || 0}/${results.screenshots?.expected || 0}`)}
      </div>
    </section>

    <section>
      <h2>Containers</h2>
      <table>
        <thead><tr><th>Service</th><th>Container</th><th>Status</th><th>Health</th><th>Result</th></tr></thead>
        <tbody>${svcRows || '<tr><td colspan="5">No data</td></tr>'}</tbody>
      </table>
    </section>

    <section>
      <h2>API / Frontend / Infra probes</h2>
      <table>
        <thead><tr><th>Kind</th><th>Target</th><th>HTTP</th><th>Latency</th><th>Result</th></tr></thead>
        <tbody>${probeRows || '<tr><td colspan="5">No data</td></tr>'}</tbody>
      </table>
    </section>

    <section>
      <h2>Smoke PPE (<code>--ppe-flow</code>)</h2>
      <p>${badge(results.smoke?.ok, results.smoke?.skipped ? 'SKIPPED' : results.smoke?.ok ? 'PASS' : 'FAIL')}</p>
      <pre>${escapeHtml(results.smoke?.output || '')}</pre>
    </section>

    <section>
      <h2>Screenshots (${results.screenshots?.present || 0} / ${results.screenshots?.expected || 0})</h2>
      ${missing ? `<p class="meta">Missing:</p><ul>${missing}</ul>` : '<p class="meta">ครบตามรายการ capture.mjs</p>'}
      <div class="grid">${shotCards}</div>
      <p class="meta" style="margin-top:1rem">ดูแบบเต็มใน <a href="../product-hub/ivap-product-overview.html">Product Hub</a></p>
    </section>

    <section>
      <h2>Manual sign-off (ยังไม่ครอบโดยสคริปต์)</h2>
      <ul class="manual">
        <li>☐ Live เปิด pipeline แล้วมีภาพต่อเนื่อง ≥ 5 นาที</li>
        <li>☐ Event label <code>head</code> ปรากฏใน /app/events</li>
        <li>☐ LINE / Webhook ทดสอบส่งถึงจริง</li>
        <li>☐ RTSP ≥ 3 สถานการณ์ (กลางแจ้ง / ในอาคาร / กลางคืน)</li>
      </ul>
      <p class="meta">ดูรายละเอียด: <a href="../ops-go-live-checklist.md">ops-go-live-checklist.md</a> · <a href="../สถานะงานที่เหลือ.md">สถานะงานที่เหลือ.md</a></p>
    </section>

    <section>
      <h2>Next — ก่อน PRD</h2>
      <p>รายงานนี้เป็น <strong>local gate</strong> เท่านั้น — ยังต้องทำ W1–W4 บนเครื่อง prod ตาม
        <a href="../สถานะงานที่เหลือ.md">สถานะงานที่เหลือ.md</a>
        (deploy, secrets, TLS, tenant จริง, เอกสาร 【FILL】).</p>
    </section>
  </main>
</body>
</html>`;
}

async function main() {
  fs.mkdirSync(OUT_DIR, { recursive: true });

  let services = { ok: true, services: [] };
  let probes = { ok: true, http: [], execs: [] };
  let smoke = { skipped: true, ok: true, output: 'screenshots-only' };

  if (!screenshotsOnly) {
    console.log('Collecting docker compose services...');
    services = collectServices();
    console.log(`  ${services.services.length} services, ok=${services.ok}`);

    console.log('Probing HTTP + exec...');
    probes = await collectProbes();
    console.log(`  probes ok=${probes.ok}`);

    smoke = runSmoke();
    console.log(`  smoke ok=${smoke.ok} skipped=${!!smoke.skipped}`);
  } else if (fs.existsSync(RESULTS_PATH)) {
    const prev = JSON.parse(fs.readFileSync(RESULTS_PATH, 'utf8'));
    services = prev.services || services;
    probes = prev.probes || probes;
    smoke = prev.smoke || smoke;
  }

  console.log('Scanning screenshots...');
  const screenshots = collectScreenshots();
  console.log(`  ${screenshots.present}/${screenshots.expected} present`);

  const summary = {
    ok: !!(services.ok && probes.ok && smoke.ok && screenshots.ok),
  };

  const results = {
    generatedAt: new Date().toISOString(),
    apiBase: API_BASE,
    feBase: FE_BASE,
    summary,
    services,
    probes,
    smoke,
    screenshots,
  };

  fs.writeFileSync(RESULTS_PATH, JSON.stringify(results, null, 2) + '\n', 'utf8');
  fs.writeFileSync(HTML_PATH, generateHtml(results), 'utf8');
  console.log(`Wrote ${RESULTS_PATH}`);
  console.log(`Wrote ${HTML_PATH}`);
  console.log(summary.ok ? 'OVERALL PASS' : 'OVERALL FAIL (see missing screens / failed probes)');
  process.exit(summary.ok ? 0 : 1);
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
