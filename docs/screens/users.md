# ผู้ใช้ — `users`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`users`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/users.png`  
**Priority:** **P1**

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `users` |
| **Route** | `/app/users` |
| **Role** | `tenant` |
| **Component หลัก** | `user-management.component.ts` |
| **Dialogs** | `user-dialog`, `face-enroll-dialog`, `confirm-dialog` (lazy import) |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

บัญชี tenant — CRUD, RBAC custom role, สถานะใบหน้า, export

**PPE:** สร้าง operator / supervisor; ไม่จำเป็นสำหรับ PPE-only ถ้า admin เดียว

---

## 3. โครงสร้าง UI

```
toolbar: search, add user, export Excel/PDF
mat-table: name, email, role chip, face status, active, actions menu
app-ivap-paginator (20/page)
skeleton / empty / load-error retry
```

Actions menu: edit, deactivate, face enroll (dialog/full page), clear embedding

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Add / Edit | dialog | CRUD + custom role assignment |
| Deactivate | confirm | `UserService.deactivate` |
| Face enroll | dialog หรือ full page | `/app/users/:id/face` |
| Clear face | confirm | `UserService.clearFace` |
| Search | debounce 400ms | reload list |
| Export | Excel/PDF | current page data |

Superadmin: `?company_id=` — ไม่มี id → empty (ต้องเลือก company ก่อน)

---

## 5. User flows

1. Users → Add → กำหนด role
2. (Optional) Face enroll สำหรับ InsightFace pipeline
3. Export รายชื่อ audit

---

## 6. ฟอร์ม / Validation

User dialog: email, name, role, password (create), custom RBAC role

---

## 7. API / Services

| การกระทำ | Endpoint | Service |
|----------|----------|---------|
| List | GET `/users` | `UserService.list` |
| CRUD | REST users | `UserService` |
| RBAC assign | PUT `/enterprise/rbac/users/{id}/assignment` | via dialog |
| Face | upload/clear | `UserService.uploadFace`, `clearFace` |

---

## 8. Guards / Redirects

Tenant guard; superadmin ต้องมี company context

---

## 9. Feature flags

Enterprise RBAC roles ใน dialog

---

## 10. i18n

Prefix `USERS.*`, `TOAST.USER_*`, `CONFIRM_DIALOG.*`

---

## 11. Responsive

Table horizontal scroll; toolbar stack mobile

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `users.png` | ~1184×814 (#main-content) | — |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| CRUD user | ☐ | |
| Custom role | ☐ | enterprise |
| Face status column | ☑ | |
| Superadmin company_id | ☑ | |
| Export | ☑ | |

---

## 14. Known gaps / backlog

- Export เฉพาะหน้าปัจจุบัน ไม่ใช่ทั้ง tenant
- Face full page → [face-enroll.md](./face-enroll.md)
