# คู่มือหน้าจอ (Screen Guide)

HTML คู่มือใช้งานทุกหน้าเว็บ IVAP — **แคปจริง** + **วัตถุประสงค์** + **วิธีใช้** จัดเป็นหน้าหลัก/หน้าลูก กรองตาม role `public` / `tenant` / `superadmin`

**มาตรฐานแคป (ค่าเริ่มต้น):** ธีม **light** · crop **`#main-content`** (tenant/superadmin) · viewport **1440×900** · public/auth/error = viewport เต็ม · landing = full-page scroll

## เปิดดู

```powershell
# จาก repo root — serve ที่ docs/ เพื่อให้ ../product-hub/screenshots/ โหลดได้
python -m http.server 8768 --directory docs
# เปิด http://localhost:8768/screen-guide/ivap-screen-guide.html
```

หรือเปิดไฟล์ [`ivap-screen-guide.html`](./ivap-screen-guide.html) โดยตรง — ภาพอยู่ที่ [`screenshots/`](./screenshots/) (sync จาก `product-hub/screenshots/` ตอน build)

**หมายเหตุ:** หลัง `build-html.mjs` จะ copy PNG ไป `docs/screen-guide/screenshots/` ให้ path `screenshots/{id}.png` ใช้ได้ทั้งเปิดไฟล์ตรงและ HTTP server

Header ของคู่มือแสดง **BUILD_META** (วันที่ build, มาตรฐานแคป) — ใต้ภาพแต่ละ card มี caption สั้น (ยกเว้นหน้าที่ `noShot: true`)

## Refresh ทั้งชุด (แนะนำ)

```powershell
# จาก repo root — แคป light + rebuild HTML + ตรวจ id vs PNG
.\scripts\refresh-screen-guide.ps1 -Light

# rebuild อย่างเดียว (ไม่แคปใหม่)
.\scripts\refresh-screen-guide.ps1
```

## อัปเดตเนื้อหา / แคป (ทีละชั้น)

| ชั้น | ที่อยู่ |
|------|---------|
| **คู่มือนี้** | `PAGES` ใน [`scripts/screen-guide/build-html.mjs`](../../scripts/screen-guide/build-html.mjs) → `node scripts/screen-guide/build-html.mjs` |
| **แคป** | [`scripts/capture-product-hub-screenshots.ps1`](../../scripts/capture-product-hub-screenshots.ps1) → `docs/product-hub/screenshots/{id}.png` |
| **ตรวจ PNG** | `node scripts/screen-guide/verify-shots.mjs` |
| **สเปกละเอียด** | [`docs/screens/{id}.md`](../screens/) |
| **Product Hub** | [`ivap-product-overview.html`](../product-hub/ivap-product-overview.html) — overview + flat catalog (~50) |

แคปเฉพาะหน้าลูก AI Studio:

```powershell
$env:IVAP_THEME='light'
$env:IVAP_CAPTURE_ONLY='ai-studio-dataset-detail,ai-studio-annotation-editor,ai-studio-training-detail'
$env:IVAP_SKIP_SUPER='1'
node scripts/product-hub-screenshots/capture.mjs
node scripts/screen-guide/build-html.mjs
```

`ai-studio-annotation-editor` ตั้ง `noShot: true` ใน `PAGES` จนกว่า seed จะมี dataset + ภาพ (แคปจะข้ามถ้าไม่มีข้อมูล)

## ความสัมพันธ์เอกสาร

- **Screen Guide** = **คู่มือ HTML หลัก** สำหรับ walkthrough (hierarchy + role + TOC)
- **Product Hub** = product overview + flat screen cards
- **Screen specs** = รายละเอียด component / API / flows
