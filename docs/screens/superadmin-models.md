# Superadmin — Global Models — `superadmin-models`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`superadmin-models`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/superadmin-models.png`  
**Route:** `/superadmin/models` · **Priority:** **P0**

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `superadmin-models` |
| **Component** | `global-models.component.ts` |
| **Dialog** | `AIModelDialogComponent` (mode `superadmin`) |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

แจกจ่ายน้ำหนัก `.pt` ระดับ platform — PPE starter pack, upload, versions, active flag

**PPE:** รัน `scripts/bootstrap-ppe-models.ps1` แล้วตรวจที่หน้านี้

---

## 3. โครงสร้าง UI

```
header + upload/add
mat-table: name, model_type, version, is_active, actions
skeleton / empty / load-error
```

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Add / Edit | dialog | upload global model, version history |
| Toggle active | ใน dialog | เปิด/ปิด distribution |

Tenant copy ใช้ที่ [ai-models.md](./ai-models.md) (`listForCompany`)

---

## 5. User flows

1. Superadmin → Models
2. Upload / verify PPE weights active
3. Tenant admin เห็น model ใน pipeline wizard

---

## 6. ฟอร์ม / Validation

AIModelDialog superadmin mode — file .pt required

---

## 7. API / Services

| การกระทำ | Service |
|----------|---------|
| List global | `AIModelService.list()` |
| Upload/version | dialog → AIModelService |

Smoke: `docker compose exec api python -m scripts.sync_platform_models`

---

## 8. Guards / Redirects

Superadmin guard

---

## 9. Feature flags

—

---

## 10. i18n

Prefix `GLOBAL_MODELS.*`, shared AI model keys

---

## 11. Responsive

Table scroll mobile

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `superadmin-models.png` | ~1184×814 (#main-content) | — |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist (§I.2 #2)

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| PPE weights visible | ☐ | bootstrap script |
| Upload dialog | ☐ | |
| Active flag | ☑ | |

---

## 14. Known gaps / backlog

- ไม่มี promote จาก training ที่นี่ — อยู่ AI Studio tenant path
