# Profile — `profile`

**อัปเดต:** 2026-06-19  
**Product Hub:** [`profile`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/profile.png`  
**Route:** `/app/profile` · `/superadmin/profile` · **Priority:** P1

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `profile` |
| **Role** | tenant / superadmin (component เดียวกัน) |
| **Layout shell** | `TenantLayoutComponent` หรือ `SuperadminLayoutComponent` |
| **Component** | `features/profile/profile.component.ts` |
| **Guard** | `authGuard` (+ `tenantGuard` / `superadminGuard` ตาม prefix) |
| **CanDeactivate** | `UnsavedChangesGuard` — profile form หรือ password form dirty |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

ดูข้อมูลบัญชี แก้ชื่อ-นามสกุล และเปลี่ยนรหัสผ่าน — ทุก role ที่ login แล้ว

อีเมล read-only; admin จัดการ user อื่นผ่าน `/app/users`

---

## 3. โครงสร้าง UI

```
page-header (PROFILE.TITLE + SUBTITLE)
max-w-2xl mx-auto:
  Card 1 — User info
    full_name (mat-form-field editable)
    email, role badge (read-only)
    Save profile button
  Card 2 — Change password
    oldPassword, newPassword + strength meter, confirmPassword
    submit → onChangePassword()
```

| Section | องค์ประกอบ | หมายเหตุ |
|---------|------------|----------|
| Info | `ivapField="form"` full_name | `UserService.updateMe` |
| Info | glass inset rows | email, role |
| Password | `app-auth-field` ×3 | M3 flat submit |

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Load | ngOnInit | `AuthService.getMe()` |
| Save profile | valid + dirty | `PUT /users/me` |
| Submit password | valid form | POST change-password |
| Mismatch confirm | client | toast PASSWORD_MISMATCH |
| Wrong old password | API 400 | toast จาก detail |
| Success profile | — | patch form + toast PROFILE_SAVED |
| Success password | — | reset form + toast |

---

## 5. User flows

### Happy path

1. คลิก avatar/menu → Profile
2. แก้ชื่อ-นามสกุล → Save profile
3. (ถ้าต้องการ) เปลี่ยนรหัส → login ครั้งถัดไปใช้รหัสใหม่

### Edge cases

| กรณี | พฤติกรรมที่คาดหวัง |
|------|-------------------|
| GET /me fail | toast LOAD_FAIL, skeleton หาย |
| ออกกลางกรอกฟอร์ม | UnsavedChangesGuard confirm |
| SSO-only user | change password อาจถูก backend ปฏิเสธ |

---

## 6. ฟอร์ม / Validation

| Field | Rule |
|-------|------|
| `full_name` | required |
| `oldPassword` | required |
| `newPassword` | required, minLength 8 |
| `confirmPassword` | required, ต้องตรง newPassword |

---

## 7. API / Services

| การกระทำ | Method | Endpoint | Service |
|----------|--------|----------|---------|
| Current user | GET | `/api/v1/auth/me` | `AuthService.getMe` |
| Update name | PUT | `/api/v1/users/me` | `UserService.updateMe` |
| Change password | POST | `/api/v1/auth/change-password` | `AuthService.changePassword` |

Body profile: `{ full_name }` · Body password: `{ old_password, new_password }`

**หมายเหตุ:** อย่าใช้ `PUT /users/{id}` จากหน้านี้ — role `user` ไม่มี `users:write`

---

## 8. Guards / Redirects

| เงื่อนไข | ปลายทาง |
|----------|---------|
| ไม่ login | `/login` |
| Superadmin route | `/superadmin/profile` ใน superadmin shell |

---

## 9. Feature flags

*(ไม่มี)*

---

## 10. i18n

| Prefix | ตัวอย่าง key |
|--------|-------------|
| `PROFILE.*` | `TITLE`, `FULL_NAME`, `SAVE_PROFILE`, `PROFILE_SAVED`, `CHANGE_PASSWORD` |

---

## 11. Responsive

| Breakpoint | พฤติกรรม |
|------------|----------|
| Mobile | `max-w-2xl` full width padding sm:p-6 |
| Desktop | centered column |

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `profile.png` | ~1184×814 (#main-content) | tenant `/app/profile` (Hub id เดียว) |

Superadmin UI เหมือนกัน — ไม่แคปซ้ำ

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| ครอบคลุม user journey ที่กำหนด | ☐ | self-service name + password |
| UX ชัด / ภาษาไทยครบ key หลัก | ☐ | |
| ใช้งานได้ end-to-end | ☐ | |
| Mobile layout ไม่แตก | ☐ | |
| ไม่มี error ใน console ขณะใช้งานปกติ | ☐ | |
| Layout OK (H11–H14) | ☑ | `app-page-header` + `ivap-page-narrow` + `ivap-panel-body` (2026-06-19) |

---

## 14. Known gaps / backlog

- ไม่แก้อีเมล / avatar ที่นี่
- ไม่มี 2FA settings ที่นี่ (ดู Settings → Security สำหรับ session policy)
- `PUT /users/me/preferences` ยังไม่มี UI (P2 ถ้ามี use case)
