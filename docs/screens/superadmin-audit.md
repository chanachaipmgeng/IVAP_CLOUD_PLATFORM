# Superadmin — Audit Logs — `superadmin-audit`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`superadmin-audit`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/superadmin-audit.png`  
**Route:** `/superadmin/audit-logs` · **Priority:** **P1**

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `superadmin-audit` |
| **Layout** | `SuperadminOpsLayoutComponent` |
| **Component** | `audit-logs.component.ts` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

Compliance trail ระดับ platform — กรอง action/user/company/resource, ดู detail JSON

---

## 3. โครงสร้าง UI

```
filter form: company_id, user_id, action, resource_type
DataTableToolbar + mat-table
app-ivap-paginator (50/page)
SideDrawerComponent — full detail JSON
```

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Apply filters | ปุ่ม | fetch page 0 |
| View detail | row | side drawer |
| Paginate | ivap-paginator | server skip/limit |

---

## 5. User flows

1. Audit logs → filter `action=login` หรือ company id
2. เปิด drawer ดู payload
3. Export manual (copy JSON) — ไม่มี export ปุ่มในหน้า

---

## 6. ฟอร์ม / Validation

Filter strings optional

---

## 7. API / Services

| การกระทำ | Service |
|----------|---------|
| List audit | `SuperadminPlatformService.listAuditLogs` |

---

## 8. Guards / Redirects

Superadmin ops layout

---

## 9. Feature flags

—

---

## 10. i18n

Prefix `AUDIT.*`

---

## 11. Responsive

Drawer full-width mobile; table scroll

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `superadmin-audit.png` | ~1184×814 (#main-content) | — |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist (§I.2 #4)

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Filter + paginate | ☑ | |
| Detail drawer | ☑ | |
| Enterprise actions logged | ☐ | backend |

---

## 14. Known gaps / backlog

- ไม่มี date range filter ใน UI (อาจ backend support แต่ไม่ exposed)
