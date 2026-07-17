#!/usr/bin/env node
/**
 * i18n completeness gate.
 *
 * 1. en.json and th.json must have IDENTICAL flattened key sets.
 * 2. Every string-literal translation key referenced in src/app via
 *    `'KEY' | translate`, `.instant('KEY')`, `.get('KEY')`, `.stream('KEY')`
 *    must exist in en.json.
 *
 * Dynamically-built keys (e.g. `MEDIA_STREAM_KIND.${kind}`) are not string
 * literals so they are skipped — list any such *prefixes* in DYNAMIC_ALLOWLIST
 * if a literal-looking partial ever trips the check.
 *
 * Exit non-zero on any problem. Usage: `node scripts/i18n-check.mjs`
 */
import { readFileSync, readdirSync, statSync, existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join, extname } from 'node:path';

const __dirname = dirname(fileURLToPath(import.meta.url));
const ROOT = join(__dirname, '..');
// Support both the Nx workspace layout (apps/frontend/src) and a plain Angular
// CLI layout (src) so the gate keeps working across the restructure.
const APP_ROOT = existsSync(join(ROOT, 'apps', 'frontend', 'src'))
  ? join(ROOT, 'apps', 'frontend')
  : ROOT;
const I18N_DIR = join(APP_ROOT, 'src', 'assets', 'i18n');
const SRC_DIR = join(APP_ROOT, 'src', 'app');

/** Prefixes of keys that are composed at runtime — never flagged as missing. */
const DYNAMIC_ALLOWLIST = [
  'MEDIA_STREAM_KIND.', // mediaStreamKindI18nKey(kind) — enum value suffix
];

/** A translation key: uppercase first segment + at least one dotted segment. */
const KEY_SHAPE = /^[A-Z][A-Z0-9_]*(?:\.[A-Za-z0-9_]+)+$/;

function flatten(obj, prefix = '', out = new Set()) {
  for (const [k, v] of Object.entries(obj)) {
    const key = prefix ? `${prefix}.${k}` : k;
    if (v && typeof v === 'object' && !Array.isArray(v)) {
      flatten(v, key, out);
    } else {
      out.add(key);
    }
  }
  return out;
}

function walk(dir, exts, files = []) {
  for (const name of readdirSync(dir)) {
    const full = join(dir, name);
    const st = statSync(full);
    if (st.isDirectory()) {
      walk(full, exts, files);
    } else if (exts.includes(extname(name))) {
      files.push(full);
    }
  }
  return files;
}

function extractKeys(text) {
  const keys = new Set();
  // 'KEY' | translate   /   "KEY" | translate
  const pipeRe = /(['"])([A-Za-z0-9_.]+)\1\s*\|\s*translate/g;
  // .instant('KEY' | .get('KEY' | .stream('KEY'
  const svcRe = /\.(?:instant|get|stream)\(\s*(['"])([A-Za-z0-9_.]+)\1/g;
  for (const re of [pipeRe, svcRe]) {
    let m;
    while ((m = re.exec(text)) !== null) {
      const key = m[2];
      if (KEY_SHAPE.test(key)) keys.add(key);
    }
  }
  return keys;
}

function isAllowed(key) {
  return DYNAMIC_ALLOWLIST.some((p) => key.startsWith(p));
}

let failed = false;
const problem = (msg) => {
  failed = true;
  console.error(`✗ ${msg}`);
};

// --- 1. Locale parity -------------------------------------------------------
const en = flatten(JSON.parse(readFileSync(join(I18N_DIR, 'en.json'), 'utf8')));
const th = flatten(JSON.parse(readFileSync(join(I18N_DIR, 'th.json'), 'utf8')));

const missingInTh = [...en].filter((k) => !th.has(k)).sort();
const missingInEn = [...th].filter((k) => !en.has(k)).sort();
if (missingInTh.length) {
  problem(`${missingInTh.length} key(s) in en.json but MISSING from th.json:`);
  missingInTh.forEach((k) => console.error(`    th  ${k}`));
}
if (missingInEn.length) {
  problem(`${missingInEn.length} key(s) in th.json but MISSING from en.json:`);
  missingInEn.forEach((k) => console.error(`    en  ${k}`));
}

// --- 2. Referenced keys exist ----------------------------------------------
const files = walk(SRC_DIR, ['.ts', '.html']);
const usedMissing = new Map(); // key -> sample file
for (const f of files) {
  const text = readFileSync(f, 'utf8');
  for (const key of extractKeys(text)) {
    if (isAllowed(key)) continue;
    if (!en.has(key) && !usedMissing.has(key)) {
      usedMissing.set(key, f.replace(ROOT, '.'));
    }
  }
}
if (usedMissing.size) {
  problem(`${usedMissing.size} referenced key(s) MISSING from en.json:`);
  for (const [key, file] of [...usedMissing].sort()) {
    console.error(`    ${key}   (e.g. ${file})`);
  }
}

if (failed) {
  console.error('\ni18n:check FAILED');
  process.exit(1);
}
console.log(
  `i18n:check OK — ${en.size} keys, en/th in sync, all referenced keys present`,
);
