/**
 * Sync docs/screens/*.md screenshot sections to current capture standards.
 * Run: node scripts/product-hub-screenshots/sync-screen-docs.mjs
 */

import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SCREENS_DIR = path.resolve(__dirname, '../../docs/screens');

const FOOTER =
  '**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\\..\\scripts\\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)';

const VIEWPORT = {
  content: '~1184×814 (#main-content)',
  viewport: '1440×900',
  fullPage: '1440×… (full-page)',
  mobile: '390×844',
};

const KIND = {
  landing: 'fullPage',
  login: 'viewport',
  register: 'viewport',
  'forgot-password': 'viewport',
  'error-403': 'viewport',
  'error-404': 'viewport',
  'error-500': 'viewport',
  'sso-complete': 'manual',
};

function kindForFile(file) {
  const id = file.replace(/\.md$/, '');
  if (KIND[id]) return KIND[id];
  if (id.startsWith('superadmin-')) return 'content';
  return 'content';
}

function viewportFor(kind, file) {
  if (file.endsWith('-mobile.png')) return VIEWPORT.mobile;
  if (file === 'landing.png') return VIEWPORT.fullPage;
  if (kind === 'content') return VIEWPORT.content;
  if (kind === 'fullPage') return VIEWPORT.fullPage;
  if (kind === 'viewport') return VIEWPORT.viewport;
  return VIEWPORT.content;
}

function stripFooter(section) {
  return section.replace(/\n?\*\*มาตรฐานแคป:\*\*[^\n]*(?:\n|$)/g, '').trimEnd();
}

function withFooter(section) {
  return `${stripFooter(section)}\n\n${FOOTER}\n`;
}

function upgradeTwoColumnTables(section, kind) {
  // | file | 1440×900 |
  section = section.replace(
    /^\| (`[^`]+\.png`) \| 1440×900 \|$/gm,
    (line, file) => {
      const vp = viewportFor(kind, file.replace(/`/g, ''));
      return `| ${file} | ${vp} | — |`;
    },
  );

  // | file | 1440×900, note |  (wrong column)
  section = section.replace(
    /^\| (`[^`]+\.png`) \| 1440×900,\s*([^|]+) \|$/gm,
    (line, file, note) => {
      const vp = viewportFor(kind, file.replace(/`/g, ''));
      return `| ${file} | ${vp} | ${note.trim()} |`;
    },
  );

  // | file | ~1184×814 (#main-content), note | in 2-col table
  section = section.replace(
    /^\| (`[^`]+\.png`) \| ~1184×814 \(#main-content\),\s*([^|]+) \|$/gm,
    (line, file, note) => `| ${file} | ${VIEWPORT.content} | ${note.trim()} |`,
  );

  // Promote 2-col headers
  if (section.includes('| ไฟล์ | Viewport |') && !section.includes('| ไฟล์ | Viewport | หมายเหตุ |')) {
    section = section.replace('| ไฟล์ | Viewport |', '| ไฟล์ | Viewport | หมายเหตุ |');
    section = section.replace('|------|----------|', '|------|----------|----------|');
    section = section.replace(
      /^\| (`[^`]+\.png`) \| ([^|]+) \|$/gm,
      (line, file, vp) => {
        if (vp.trim() === '—') return line;
        if (vp.includes('1440×900') || vp.includes('~1184') || vp.includes('390×') || vp.includes('1440×…')) {
          return `| ${file} | ${vp.trim()} | — |`;
        }
        return line;
      },
    );
  }

  if (section.includes('| ไฟล์ | หมายเหตุ |') && !section.includes('Viewport')) {
    section = section.replace('| ไฟล์ | หมายเหตุ |', '| ไฟล์ | Viewport | หมายเหตุ |');
    section = section.replace('|------|----------|', '|------|----------|----------|');
    section = section.replace(
      /^\| (`[^`]+\.png`) \| ~1184×814 \(#main-content\),\s*([^|]+) \|$/gm,
      (line, file, note) => `| ${file} | ${VIEWPORT.content} | ${note.trim()} |`,
    );
  }

  return section;
}

function proseToTable(section, kind, id) {
  const vp = viewportFor(kind, `${id}.png`);

  const proseDash = section.match(/^(`[^`]+\.png`)\s*—\s*(.+)$/m);
  if (proseDash && !section.includes('| Viewport |')) {
    const [, file, note] = proseDash;
    const fileName = file.replace(/`/g, '');
    section = section.replace(
      proseDash[0],
      `| ไฟล์ | Viewport | หมายเหตุ |\n|------|----------|----------|\n| ${file} | ${viewportFor(kind, fileName)} | ${note.trim()} |`,
    );
  }

  const bare = section.match(/^(`[^`]+\.png`)(?:\s*\(([^)]+)\))?\s*$/m);
  if (bare && !section.includes('| Viewport |')) {
    const [, file, paren] = bare;
    const fileName = file.replace(/`/g, '');
    section = section.replace(
      bare[0],
      `| ไฟล์ | Viewport | หมายเหตุ |\n|------|----------|----------|\n| ${file} | ${viewportFor(kind, fileName)} | ${paren || '—'} |`,
    );
  }

  const semi = section.match(/^(`[^`]+\.png`)\s*\(([^)]+)\);\s*(.+)$/m);
  if (semi && !section.includes('| Viewport |')) {
    const [, file, paren, rest] = semi;
    const fileName = file.replace(/`/g, '');
    section = section.replace(
      semi[0],
      `| ไฟล์ | Viewport | หมายเหตุ |\n|------|----------|----------|\n| ${file} | ${viewportFor(kind, fileName)} | ${paren}; ${rest.trim()} |`,
    );
  }

  if (id === 'company' && section.includes('ควรเพิ่ม')) {
    section = `| ไฟล์ | Viewport | หมายเหตุ |\n|------|----------|----------|\n| \`company.png\` | ${VIEWPORT.content} | มีใน SCREENS + capture batch |`;
  }

  if (id === 'error-403' && section.includes('Optional')) {
    section = `| ไฟล์ | Viewport | หมายเหตุ |\n|------|----------|----------|\n| \`error-403.png\` | ${VIEWPORT.viewport} | full-page centered, ไม่มี app shell |`;
  }
  if (id === 'error-404' && section.includes('Optional')) {
    section = `| ไฟล์ | Viewport | หมายเหตุ |\n|------|----------|----------|\n| \`error-404.png\` | ${VIEWPORT.viewport} | wildcard route — full-page centered |`;
  }
  if (id === 'error-500' && section.trim().length < 40) {
    section = `| ไฟล์ | Viewport | หมายเหตุ |\n|------|----------|----------|\n| \`error-500.png\` | ${VIEWPORT.viewport} | full-page centered, ไม่มี app shell |`;
  }

  return section;
}

function syncSection(body, kind, id) {
  let section = stripFooter(body);
  section = proseToTable(section, kind, id);
  section = upgradeTwoColumnTables(section, kind);

  // Normalize existing 3-col rows
  section = section.replace(
    /^\| (`[^`]+\.png`) \| ([^|]+?) \| ([^|]*?) \|$/gm,
    (line, file, vpCol, note) => {
      const fileName = file.replace(/`/g, '');
      if (kind === 'manual') return line;
      const vp = viewportFor(kind, fileName);
      if (vpCol.includes('1440×900') && kind === 'content') {
        return `| ${file} | ${vp} | ${note.trim() || '—'} |`;
      }
      if (fileName === 'login-mobile.png' || fileName === 'landing-mobile.png') {
        return `| ${file} | ${VIEWPORT.mobile} | ${note.trim()} |`;
      }
      if (fileName === 'landing.png') {
        return `| ${file} | ${VIEWPORT.fullPage} | ${note.trim()} |`;
      }
      return line;
    },
  );

  if (kind !== 'manual') section = withFooter(section);
  return section;
}

function syncFile(filePath) {
  const id = path.basename(filePath, '.md');
  if (id === 'README' || id === '_TEMPLATE') return { id, changed: false };

  const kind = kindForFile(path.basename(filePath));
  let text = fs.readFileSync(filePath, 'utf8');
  const patterns = [
    /## 12\. Screenshots\r?\n([\s\S]*?)(?=\r?\n---\r?\n|\r?\n## \d+\.)/,
    /## 13\. Screenshots\r?\n([\s\S]*?)(?=\r?\n---\r?\n|\r?\n## \d+\.)/,
  ];

  let changed = false;
  for (const re of patterns) {
    const m = text.match(re);
    if (!m) continue;
    const oldBody = m[1];
    const newBody = syncSection(oldBody, kind, id);
    if (newBody.trim() !== oldBody.trim()) {
      text = text.replace(re, (full, body) => full.replace(body, `\n${newBody}\n`));
      changed = true;
    }
    break;
  }

  if (changed) fs.writeFileSync(filePath, text, 'utf8');
  return { id, changed, kind };
}

const files = fs.readdirSync(SCREENS_DIR).filter((f) => f.endsWith('.md'));
const results = files.map((f) => syncFile(path.join(SCREENS_DIR, f)));
const updated = results.filter((r) => r.changed);
console.log(`Synced ${updated.length}/${files.length} files`);
for (const r of updated) console.log(`  ✓ ${r.id}.md (${r.kind})`);
