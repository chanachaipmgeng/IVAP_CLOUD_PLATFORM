/**
 * Report PAGES ids missing PNG in docs/product-hub/screenshots/
 * Run: node scripts/screen-guide/verify-shots.mjs
 */
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const buildSrc = fs.readFileSync(path.join(__dirname, 'build-html.mjs'), 'utf8');
const m = buildSrc.match(/const PAGES = \[([\s\S]*?)\];\s*\n\s*const ROLE_LABEL/);
if (!m) {
  console.error('Could not parse PAGES from build-html.mjs');
  process.exit(1);
}

const pagesBody = m[1];
const pages = [];
for (const match of pagesBody.matchAll(/\{ id: '([^']+)'([\s\S]*?)(?=\n  \{ id:|\n\];|\n\];)/g)) {
  pages.push({ id: match[1], noShot: /noShot:\s*true/.test(match[2]) });
}
// Last entry may not match lookahead — collect any ids missed by block parse
const allIds = [...pagesBody.matchAll(/\{ id: '([^']+)'/g)].map((x) => x[1]);
for (const id of allIds) {
  if (!pages.some((p) => p.id === id)) {
    const idx = pagesBody.indexOf(`{ id: '${id}'`);
    const slice = pagesBody.slice(idx, idx + 600);
    pages.push({ id, noShot: /noShot:\s*true/.test(slice) });
  }
}
pages.sort((a, b) => allIds.indexOf(a.id) - allIds.indexOf(b.id));

const shotDir = path.resolve(__dirname, '../../docs/product-hub/screenshots');
const shots = new Set(
  fs.readdirSync(shotDir).filter((f) => f.endsWith('.png')).map((f) => f.replace(/\.png$/, '')),
);

const pageIds = new Set(pages.map((p) => p.id));
const missing = pages.filter((p) => !p.noShot && !shots.has(p.id));
const orphans = [...shots].filter((id) => !pageIds.has(id));

console.log(`PAGES: ${pages.length} · need shot: ${pages.filter((p) => !p.noShot).length} · PNG: ${shots.size}`);
if (missing.length) {
  console.log('\nMissing PNG:');
  for (const p of missing) console.log(`  - ${p.id}.png`);
}
if (orphans.length) {
  console.log('\nOrphan PNG (not in PAGES):');
  for (const id of orphans.sort()) console.log(`  - ${id}.png`);
}
if (missing.length) process.exit(1);
