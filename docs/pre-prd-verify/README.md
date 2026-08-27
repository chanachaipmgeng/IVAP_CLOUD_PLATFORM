# Pre-PRD Local Verify

รายงานตรวจ Docker โลคัลก่อนขึ้น production — สุขภาพ container, HTTP probes, smoke PPE, และความครบของ snapshot หน้าจอ

## เปิดรายงาน

```powershell
# จาก repo root
python -m http.server 8767 --directory docs/pre-prd-verify
# เปิด http://localhost:8767/ivap-pre-prd-verify.html
```

หรือเปิดไฟล์ [`ivap-pre-prd-verify.html`](./ivap-pre-prd-verify.html) โดยตรง (ภาพ relative ไป `../product-hub/screenshots/`)

## รันตรวจใหม่

```powershell
# จาก repo root — ตรวจ containers + probes + smoke + สแกนภาพที่มีอยู่
.\scripts\pre-prd-local-verify.ps1

# แคปหน้าจอใหม่แล้วสร้างรายงาน
.\scripts\pre-prd-local-verify.ps1 -CaptureFirst

# ข้าม smoke (เร็ว)
.\scripts\pre-prd-local-verify.ps1 -SkipSmoke
```

ผลลัพธ์:

| ไฟล์ | เนื้อหา |
|------|---------|
| [`results.json`](./results.json) | ข้อมูลดิบ (services, probes, smoke, screenshots) |
| [`ivap-pre-prd-verify.html`](./ivap-pre-prd-verify.html) | รายงานสำหรับ sign-off |

แคปภาพใช้ [`scripts/capture-product-hub-screenshots.ps1`](../../scripts/capture-product-hub-screenshots.ps1) → `docs/product-hub/screenshots/`

## Manual ที่ยังต้องติ๊กเอง

- Live มีเฟรม ≥ 5 นาที
- Event `head` + LINE/Webhook จริง
- RTSP 3 สถานการณ์

ดู [ops-go-live-checklist.md](../ops-go-live-checklist.md) §W2 และ [สถานะงานที่เหลือ.md](../สถานะงานที่เหลือ.md)
