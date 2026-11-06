# Settings — Data Exports — `settings-data-exports`

**อัปเดต:** 2026-06-16  
**Product Hub:** ยังไม่มี SCREENS entry · Snapshot: optional `settings-data-exports.png`  
**Route:** `/app/settings/data-exports` · **Priority:** P2

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `settings-data-exports` |
| **Layout shell** | `SettingsLayoutComponent` |
| **Component** | `settings-data-exports.component.ts` → `DataExportsPanelComponent` |
| **Guard** | `settingsPermissionGuard('settings:write')` |

Nav: แสดงเมื่อ `canManageEnterprise()` (enterprise pack)

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

ขอ export ข้อมูล tenant (GDPR full export) — ดูสถานะ job และดาวน์โหลดไฟล์เมื่อเสร็จ

---

## 3. โครงสร้าง UI

```
DataExportsPanelComponent
  header + "New export" button
  table: id (8 char) | type | status badge | requested | download link
```

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| New export | click | POST `gdpr_full` job |
| Download | link | `resolveApiMediaUrl(file_path)` new tab |
| ngOnInit | load | GET jobs limit 50 |

---

## 5. User flows

1. Settings → Data exports
2. New export → toast queued
3. รอ status `completed` → Download ZIP

---

## 6. ฟอร์ม / Validation

*(ไม่มีฟอร์ม — export type คงที่ `gdpr_full`)*

---

## 7. API / Services

| การกระทำ | Method | Endpoint | Service |
|----------|--------|----------|---------|
| List jobs | GET | `/api/v1/data-exports` | `EnterpriseFeaturesService.getDataExportJobs` |
| Create | POST | `/api/v1/data-exports` | `createDataExportJob('gdpr_full', {})` |

---

## 8. Guards / Redirects

| เงื่อนไข | ปลายทาง |
|----------|---------|
| ไม่ enterprise | nav ซ่อน |

---

## 9. Feature flags

Enterprise features / RBAC `settings:write`

---

## 10. i18n

| Prefix | ตัวอย่าง key |
|--------|-------------|
| `DATA_EXPORTS.*` | `TITLE`, `NEW`, `DOWNLOAD`, `QUEUED` |

---

## 11. Responsive

table scroll บน mobile

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `settings-data-exports.png` | ~1184×814 (#main-content) | — |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| ครอบคลุม user journey ที่กำหนด | ☐ | |
| UX ชัด / ภาษาไทยครบ key หลัก | ☐ | |
| ใช้งานได้ end-to-end | ☐ | worker export job |
| Mobile layout ไม่แตก | ☐ | |
| ไม่มี error ใน console ขณะใช้งานปกติ | ☐ | |

---

## 14. Known gaps / backlog

- export type เดียว (`gdpr_full`) — ไม่มี UI เลือก scope
- ยังไม่มี Hub id
