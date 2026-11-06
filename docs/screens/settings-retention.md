# Settings — Retention — `settings-retention`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`settings-retention`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/settings-retention.png`  
**Route:** `/app/settings/retention` · **Priority:** **P1**

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `settings-retention` |
| **Layout shell** | `SettingsLayoutComponent` |
| **Component** | `settings-retention.component.ts` |
| **State** | `SettingsPageService.retentionForm` |
| **Guard** | `settingsPermissionGuard('settings:write')` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

กำหนดวันเก็บข้อมูลต่อ tenant — events, recordings, clips, snapshots, playground, exports, camera_streams, floor_plans

**PPE go-live:** ตั้ง retention events/snapshots ให้สอดคล้อง SLA ลูกค้า + compliance

---

## 3. โครงสร้าง UI

```
SettingsSectionHeader (RETENTION_TITLE + hint)
form grid 2 col (sm):
  events_days, recordings_days, clips_days, snapshots_days
  playground_days, exports_days, camera_streams_days, floor_plans_days
hint info panel
Save button → page.saveRetention()
```

ค่าว่าง/null = ใช้ global default (ตาม backend)

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Edit days | number input min 0 | mark dirty |
| Save | submit | PATCH `CompanySetting.retention_policy` |
| Navigate away | router | `UnsavedChangesGuard` บน settings layout |

---

## 5. User flows

1. Settings → Retention
2. ตั้ง events 90 วัน, snapshots 30 วัน
3. Save → toast success
4. Worker/cron ใช้ policy ลบข้อมูลเก่า (backend)

---

## 6. ฟอร์ม / Validation

number inputs min=0 step=1; load จาก `SettingsPageService.load()` patch retentionForm

---

## 7. API / Services

| การกระทำ | Service |
|----------|---------|
| Load settings | `SettingsPageService.load` |
| Save retention | `SettingsPageService.saveRetention` |

Storage key: `CompanySetting.retention_policy` JSON

---

## 8. Guards / Redirects

`settings:write` — read-only users redirect overview

---

## 9. Feature flags

Enterprise retention enforcement ฝั่ง worker/cron

---

## 10. i18n

Prefix `SETTINGS.RETENTION_*`, `SETTINGS.SAVE_RETENTION`

---

## 11. Responsive

Grid 1 col mobile → 2 col sm+

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `settings-retention.png` | ~1184×814 (#main-content) | — |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Load + save | ☐ | |
| Unsaved guard | ☑ | settings layout |
| All 8 fields | ☑ | |
| PPE SLA doc | ☐ | คู่มือลูกค้า |

---

## 14. Known gaps / backlog

- ไม่แสดง preview จำนวน GB ที่จะถูกลบ
- Global default ไม่แสดงในฟอร์มเมื่อใช้ inherit
