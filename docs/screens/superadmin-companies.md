# Superadmin — บริษัท — `superadmin-companies`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`superadmin-companies`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/superadmin-companies.png`  
**Route:** `/superadmin/companies` · **Priority:** **P0**

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `superadmin-companies` |
| **Role** | `superadmin` |
| **Layout shell** | `SuperadminLayoutComponent` |
| **Component** | `company-management.component.ts` |
| **Dialogs** | `company-dialog`, `company-usage-dialog` (lazy) |
| **Guard** | `authGuard` + `superadminGuard` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

จัดการ tenant — สร้าง/แก้บริษัท, suspend, feature overrides, deep-link ไป users/models/dashboard

**PPE go-live:** สร้างลูกค้าแรก, bootstrap models, ตั้ง overrides (`data_integration`, `client_bbox_overlay`, …)

---

## 3. โครงสร้าง UI

```
page-header + add company
DataTableToolbar (column visibility)
mat-table: name, slug, status chip, created_at, actions menu
app-ivap-paginator (client-side, limit 500 load)
skeleton / empty / load-error retry
```

Actions menu: edit, usage, tenant users, tenant dashboard, tenant AI models, suspend/activate

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Add / Edit | dialog | CRUD company + **feature overrides tri-state** (inherit/on/off) |
| Manage users | menu | `/app/users?company_id=` |
| AI models | menu | `/app/ai-models?company_id=` |
| Dashboard | menu | `/app/dashboard?company_id=` |
| Usage | dialog | quotas/usage snapshot |
| Toggle active | menu | PATCH `is_active` |

Feature keys ใน dialog: `client_bbox_overlay`, `data_integration`, `integration_s3_media`, `sso_login`

---

## 5. User flows

1. Login superadmin → Companies
2. Create tenant + slug
3. Set feature overrides สำหรับ PPE starter
4. Open AI models → bootstrap PPE weights
5. Manage members → tenant users

---

## 6. ฟอร์ม / Validation

Company dialog: name, slug, plan, features tri-state → sparse `feature_overrides` map

---

## 7. API / Services

| การกระทำ | Service |
|----------|---------|
| List/create/update | `CompanyService` |
| Usage | usage dialog API |

Merge overrides กับ `/system/features` ฝั่ง backend

---

## 8. Guards / Redirects

Superadmin only — non-superadmin → blocked by guard

---

## 9. Feature flags

Per-tenant overrides ใน dialog — ไม่ใช่ global flags page

---

## 10. i18n

Prefix `COMPANY_MGMT.*`, `SUPERADMIN.*`

---

## 11. Responsive

Table scroll; toolbar stack mobile

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `superadmin-companies.png` | ~1184×814 (#main-content) | — |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist (§I.2 #1)

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Create tenant | ☐ | |
| Feature overrides | ☐ | tri-state |
| Deep-link users/models | ☑ | |
| Suspend tenant | ☐ | |

---

## 14. Known gaps / backlog

- Client paginator หลัง load 500 rows — ไม่ server-side page
- Plan tier UI อาจอยู่ใน dialog — ดู company-dialog ละเอียด
