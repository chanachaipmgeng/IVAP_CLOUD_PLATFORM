# คู่มือหน้าจอ (Screen Guide)

HTML คู่มือใช้งานทุกหน้าเว็บ IVAP — **แคปจริง** + **วัตถุประสงค์** + **วิธีใช้** จัดเป็นหน้าหลัก/หน้าลูก กรองตาม role `public` / `tenant` / `superadmin`

## เปิดดู

```powershell
# จาก repo root
python -m http.server 8768 --directory docs/screen-guide
# เปิด http://localhost:8768/ivap-screen-guide.html
```

หรือเปิดไฟล์ [`ivap-screen-guide.html`](./ivap-screen-guide.html) โดยตรง (ภาพ relative ไป `../product-hub/screenshots/`)

## อัปเดตเนื้อหา / แคป

| ชั้น | ที่อยู่ |
|------|---------|
| **คู่มือนี้** | `PAGES` ใน [`scripts/screen-guide/build-html.mjs`](../../scripts/screen-guide/build-html.mjs) → `node scripts/screen-guide/build-html.mjs` |
| **แคป** | [`scripts/capture-product-hub-screenshots.ps1`](../../scripts/capture-product-hub-screenshots.ps1) → `docs/product-hub/screenshots/{id}.png` |
| **สเปกละเอียด** | [`docs/screens/{id}.md`](../screens/) |
| **Product Hub** | [`ivap-product-overview.html`](../product-hub/ivap-product-overview.html) — overview + snapshot catalog (~50) |

แคปเฉพาะหน้าลูก AI Studio:

```powershell
$env:IVAP_CAPTURE_ONLY='ai-studio-dataset-detail,ai-studio-annotation-editor,ai-studio-training-detail'
$env:IVAP_SKIP_SUPER='1'
node scripts/product-hub-screenshots/capture.mjs
```

`ai-studio-annotation-editor` จะข้ามถ้า dataset ไม่มีภาพ

## ความสัมพันธ์เอกสาร

- **Screen Guide** = คู่มือ walkthrough (hierarchy + role)
- **Product Hub** = product overview + flat screen cards
- **Screen specs** = รายละเอียด component / API / flows
