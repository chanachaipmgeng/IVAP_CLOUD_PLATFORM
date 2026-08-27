# Superadmin — Feature Flags — `superadmin-flags`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`superadmin-flags`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/superadmin-flags.png`  
**Route:** `/superadmin/feature-flags` · **Priority:** **P2**

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `superadmin-flags` |
| **Layout** | `SuperadminOpsLayoutComponent` |
| **Component** | `feature-flags.component.ts` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

Runtime toggle `ENABLE_*` flags — สอดคล้อง env + `/system/features` + tenant overrides

**หมายเหตุ:** Per-tenant override อยู่ที่ [superadmin-companies.md](./superadmin-companies.md)

---

## 3. โครงสร้าง UI

```
loading spinner
list แต่ละ flag: name + mat-slide-toggle
saving indicator per row
```

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Toggle | slide | `setFeatureFlag(name, enabled)` + toast |
| Error | revert | reload list |

---

## 5. User flows

1. Ops → Feature flags
2. เปิด `ENABLE_AI_STUDIO` สำหรับ staging
3. Tenant ยัง inherit จาก global unless company override

---

## 6. ฟอร์ม / Validation

Toggle only — boolean

---

## 7. API / Services

| การกระทำ | Service |
|----------|---------|
| Get flags map | `SuperadminPlatformService.getFeatureFlags` |
| Set flag | `setFeatureFlag` |

Frontend tenant: `SystemFeaturesService` merge

---

## 8. Guards / Redirects

Superadmin ops

---

## 9. Feature flags

Meta-page — ควบคุม flags อื่น

---

## 10. i18n

Toast EN บางส่วน (`is now on/off`) — backlog i18n

---

## 11. Responsive

Single column list

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `superadmin-flags.png` | ~1184×814 (#main-content) | — |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Load flags | ☐ | |
| Toggle persist | ☐ | restart อาจต้อง refresh features |

---

## 14. Known gaps / backlog

- ไม่แสดงคำอธิบาย flag ต่อรายการ
- ไม่แยก env read-only vs runtime mutable
