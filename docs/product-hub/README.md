# IVAP Product Hub — ภาพรวมระบบ (HTML)

ศูนย์รวม **Overview · Architecture · Tech Stack · ฟีเจอร์หลัก · หน้าจอ (Snapshots)** สำหรับเปิดดูในเบราว์เซอร์

## เปิดใช้งาน

ดับเบิลคลิกหรือเปิดผ่าน HTTP:

```
docs/product-hub/ivap-product-overview.html
```

จาก repo root:

```powershell
python -m http.server 8766 --directory docs/product-hub
# http://localhost:8766/ivap-product-overview.html
```

> แนะนำใช้ local server เพื่อโหลดภาพ `screenshots/` และ Mermaid diagram ได้สม่ำเสมอ

## แคปหน้าจออัตโนมัติ (แนะนำ)

ต้องรัน **Frontend** (`:4200`) และ **API** (`:8000`) พร้อม seed (`python -m scripts.seed_mockup`)

```powershell
# จาก repo root (Windows) — content only + dark (ค่าเริ่มต้น)
.\scripts\capture-product-hub-screenshots.ps1

# แคปเฉพาะบาง id (เช่น หลังแก้ /app/pipelines)
cd scripts\product-hub-screenshots
$env:IVAP_RETRY_IDS='pipelines'
$env:IVAP_BASE_URL='http://127.0.0.1:4203'   # nx serve บนพอร์ตว่าง — 4200 docker อาจเป็น build เก่า
$env:IVAP_CHROME_CHANNEL='chrome'             # ถ้าดิสก์เต็ม ติดตั้ง Playwright Chromium ไม่ได้
node retry-screens.mjs

# ธีมสว่าง
.\scripts\capture-product-hub-screenshots.ps1 -Light

# รวม sidebar + header (app shell เต็ม)
.\scripts\capture-product-hub-screenshots.ps1 -FullChrome
```

หรือ:

```bash
cd scripts/product-hub-screenshots
npm install
npx playwright install chromium
IVAP_BASE_URL=http://localhost:4200 IVAP_API_URL=http://localhost:8000/api/v1 npm run capture
IVAP_THEME=light IVAP_CONTENT_ONLY=1 node capture.mjs
```

**พฤติกรรมแคป (ค่าเริ่มต้น):**

| ประเภท route | วิธีแคป | ขนาดโดยประมาณ |
|--------------|---------|----------------|
| `/app/*`, `/superadmin/*` | Element `#main-content` (ไม่มี sidebar/header) | ~1184×814 (ภายใน viewport 1440×900) |
| `/`, `/login`, error pages | Viewport เต็ม | 1440×900 |
| `landing` | Full-page scroll | 1440×… (ความสูงตามเนื้อหา) |

ตัวแปรสภาพแวดล้อม (ไม่บังคับ):

| ตัวแปร / สวิตช์ | ค่าเริ่มต้น |
|-----------------|-------------|
| `IVAP_BASE_URL` | `http://localhost:4200` |
| `IVAP_API_URL` | `http://localhost:8000/api/v1` |
| `IVAP_TENANT_EMAIL` | `admin@acmemfg.com` |
| `IVAP_TENANT_PASSWORD` | `password123` |
| `IVAP_SUPER_EMAIL` | `admin@ivap.io` |
| `IVAP_VIEWPORT_WIDTH` / `HEIGHT` | `1440` / `900` |
| `IVAP_WAIT_MS` | `2800` |
| `IVAP_CONTENT_ONLY` | `1` (content only) · `0` = full app shell · สวิตช์ `-FullChrome` |
| `IVAP_THEME` | `dark` · `light` · สวิตช์ `-Light` |
| `IVAP_SKIP_SUPER` | `1` = ข้าม superadmin |
| `IVAP_RETRY_IDS` | (เฉพาะ `retry-screens.mjs`) รายการ id คั่นจุล — เช่น `pipelines,events` |
| `IVAP_CHROME_CHANNEL` | `chrome` = ใช้ Google Chrome ที่ติดตั้งแล้ว (เมื่อ `playwright install` ล้มจาก ENOSPC) |

ผลลัพธ์: `docs/product-hub/screenshots/*.png` — รีเฟรช Product Hub

**Sync เอกสาร screen specs** (หลังเปลี่ยนมาตรฐานแคป): `npm run sync-screen-docs` ใน `scripts/product-hub-screenshots/`

## ใส่ Snapshot ด้วยมือ

1. รันแอป (Docker หรือ `nx serve frontend` + API)
2. Login tenant / superadmin ตาม [AGENTS.md](../../AGENTS.md)
3. ถ่ายภาพแต่ละ route → บันทึกเป็น `screenshots/{id}.png`
4. รายการ `id` และ URL: [screenshots/README.md](./screenshots/README.md)
5. รีเฟรช Product Hub — ภาพจะแทน placeholder อัตโนมัติ

## ไฟล์ที่เกี่ยวข้อง

| ไฟล์ | คำอธิบาย |
|------|----------|
| `ivap-product-overview.html` | หน้าหลัก |
| `screenshots/` | ภาพหน้าจอ (ไม่บังคับ commit) |

## แก้คำอธิบายหน้าจอ

แก้ที่อาร์เรย์ **`SCREENS`** ใน `ivap-product-overview.html` — ฟิลด์ `purpose`, `usage[]`, `desc` แสดงในการ์ดและ hover preview

รายละเอียดเต็มต่อหน้า (component, flows, API): [`docs/screens/README.md`](../screens/README.md)

Cursor rule: `.cursor/rules/product-hub.mdc` · Skill: `.cursor/skills/ivap-full-stack/SKILL.md` § Product Hub

## ลิงก์อื่น

- [Plan Kanban](../plan-hub/ivap-plan-kanban.html) — ติดตามงาน go-live
- [One-pager PDF](../one-pager/ivap-platform-one-pager.html) — หน้าเดียว A4
- [ดัชนี docs](../README.md)
