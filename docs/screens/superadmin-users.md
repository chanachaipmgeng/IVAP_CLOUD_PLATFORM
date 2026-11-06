# Superadmin — ผู้ใช้ทั้งระบบ — `superadmin-users`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`superadmin-users`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/superadmin-users.png`  
**Route:** `/superadmin/users` · **Priority:** **P1**

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `superadmin-users` |
| **Role** | `superadmin` |
| **Component** | `platform-users.component.ts` |
| **Guard** | `superadminGuard` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

มุมมอง platform-wide ของ user ทุก tenant — ค้นหา, กรอง, CRUD, face enroll

---

## 3. โครงสร้าง UI

```
filter toolbar: company, role, search (ivapField platform widths)
DataTableToolbar + mat-table
columns: name, email, role, company, face status, active, actions
app-ivap-paginator server-side (25/page)
```

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Filters | apply | reset page → fetch |
| Add user | ปุ่ม | `UserDialogComponent` — ต้องเลือก company ก่อน |
| Edit / deactivate | row menu | user APIs |
| Face enroll | menu | dialog หรือ full page + `company_id` query |
| Go tenant users | link | `/app/users?company_id=` |

---

## 5. User flows

1. Filter company ลูกค้า PPE
2. Add company_admin
3. Face enroll สำหรับ face module

---

## 6. ฟอร์ม / Validation

Create ต้องมี `company_id` — toast warning ถ้าไม่เลือก

---

## 7. API / Services

| การกระทำ | Service |
|----------|---------|
| List platform users | `SuperadminPlatformService.listPlatformUsers` |
| User CRUD | `UserService` via shared dialog |

---

## 8. Guards / Redirects

Superadmin guard

---

## 9. Feature flags

—

---

## 10. i18n

Prefix `SUPERADMIN.*`, `USERS.*`

---

## 11. Responsive

Filter wrap; table horizontal scroll

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `superadmin-users.png` | ~1184×814 (#main-content) | — |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Filter company/role | ☑ | |
| Paginator | ☑ | |
| Add user needs company | ☑ | |

---

## 14. Known gaps / backlog

- ซ้ำบางส่วนกับ [users.md](./users.md) แต่ scope platform-wide
