#!/usr/bin/env node
/**
 * Layout spacing audit — grep anti-patterns for IVAP M3 page chrome.
 * See docs/frontend-ui-chrome.md § Layout audit checklist (H11–H14).
 *
 * Usage: node frontend/scripts/layout-audit.mjs [--strict]
 * Exit 1 when --strict and any warning found.
 */
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = fileURLToPath(new URL('.', import.meta.url));
const APP_ROOT = join(__dirname, '..', 'apps', 'frontend', 'src', 'app', 'features');
const strict = process.argv.includes('--strict');

const WHITELIST_HANDROLL_HEADER = [
  'dashboard/dashboard.component.html',
  'live-stream/live-stream.component.html',
  'users/face-enrollment/face-enrollment.component.html',
  'ai-studio/datasets/dataset-detail.component.html',
  'cameras/browser-camera-ingest',
];

const rules = [
  {
    id: 'H11-root-padding',
    re: /class="[^"]*\b(?:p-4|p-6|p-8)\b[^"]*(?:sm:p-|md:p-|lg:p-)/,
    hint: 'Root double padding — use .ivap-page-stack; shell already has p-6',
    filter: (rel, line) =>
      !rel.includes('-dialog') &&
      !rel.includes('auth/') &&
      !rel.includes('landing') &&
      (line.includes('flex-1 overflow-auto') ||
        line.includes('ivap-page-shell') ||
        line.match(/class="[^"]*\bp-4 sm:p-6 lg:p-8\b/)),
  },
  {
    id: 'H12-panel-adhoc-padding',
    re: /ivap-panel\s+p-\d|ivap-panel\s+p-4\s+sm:p-6/,
    hint: 'Use ivap-panel ivap-panel-body instead of responsive p-* on panel',
  },
  {
    id: 'H12-card-panel-stack',
    re: /class="[^"]*\bivap-panel\b[^"]*\bivap-panel\b/,
    hint: 'Do not stack card + ivap-panel on same element',
    filter: (_rel, line) => {
      const m = line.match(/class="([^"]*)"/);
      if (!m) return false;
      const classes = m[1].split(/\s+/);
      return classes.includes('card') && classes.includes('ivap-panel');
    },
  },
  {
    id: 'H13-handroll-header',
    re: /<header\s+class="page-header"/,
    hint: 'Use app-page-header (whitelist: dashboard, live-stream, detail pages)',
    filter: (rel) => !WHITELIST_HANDROLL_HEADER.some((w) => rel.replace(/\\/g, '/').includes(w)),
  },
  {
    id: 'H13-handroll-page-header-div',
    re: /<div\s+class="page-header"/,
    hint: 'Use app-page-header instead of hand-roll page-header div',
    filter: (rel) => {
      const n = rel.replace(/\\/g, '/');
      return (
        !WHITELIST_HANDROLL_HEADER.some((w) => n.includes(w)) &&
        !n.includes('settings-layout') &&
        !n.includes('ai-studio-layout')
      );
    },
  },
];

function walk(dir, files = []) {
  for (const name of readdirSync(dir)) {
    const p = join(dir, name);
    if (statSync(p).isDirectory()) walk(p, files);
    else if (/\.(html|ts)$/.test(name)) files.push(p);
  }
  return files;
}

const findings = [];

for (const file of walk(APP_ROOT)) {
  const rel = relative(join(__dirname, '..', 'apps', 'frontend', 'src', 'app'), file);
  const text = readFileSync(file, 'utf8');
  const lines = text.split('\n');
  for (const rule of rules) {
    lines.forEach((line, i) => {
      if (!rule.re.test(line)) return;
      if (rule.filter && !rule.filter(rel, line)) return;
      findings.push({ file: rel, line: i + 1, rule: rule.id, hint: rule.hint, snippet: line.trim().slice(0, 120) });
    });
  }
}

if (findings.length === 0) {
  console.log('layout-audit: OK — no anti-patterns found');
  process.exit(0);
}

console.log(`layout-audit: ${findings.length} warning(s)\n`);
for (const f of findings) {
  console.log(`[${f.rule}] ${f.file}:${f.line}`);
  console.log(`  ${f.hint}`);
  console.log(`  ${f.snippet}\n`);
}

process.exit(strict ? 1 : 0);
