# Profile — `profile`

**อัปเดต:** 2026-06-16  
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
| **CanDeactivate** | `UnsavedChangesGuard` — เฉพาะ password form dirty |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

ดูข้อมูลบัญชี (read-only) และเปลี่ยนรหัสผ่าน — ทุก role ที่ login แล้ว

ไม่แก้ชื่อ/อีเมลที่นี่ (admin จัดการผ่าน Users)

---

## 3. โครงสร้าง UI

```
page-header (PROFILE.TITLE + SUBTITLE)
max-w-2xl mx-auto:
  Card 1 — User info (read-only)
    full_name, email, role badge
    skeleton ขณะ load GET /me
  Card 2 — Change password
    oldPassword, newPassword + strength meter, confirmPassword
    submit → onChangePassword()
```

| Section | องค์ประกอบ | หมายเหตุ |
|---------|------------|----------|
| Info | glass inset rows | ไม่ editable |
| Password | `app-auth-field` ×3 | M3 flat submit |

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Load | ngOnInit | `AuthService.getMe()` |
| Submit password | valid form | POST change-password |
| Mismatch confirm | client | toast PASSWORD_MISMATCH |
| Wrong old password | API 400 | toast จาก detail |
| Success | — | reset form + toast |

---

## 5. User flows

### Happy path

1. คลิก avatar/menu → Profile
2. ตรวจสอบ email / role
3. เปลี่ยนรหัส → login ครั้งถัดไปใช้รหัสใหม่

### Edge cases

| กรณี | พฤติกรรมที่คาดหวัง |
|------|-------------------|
| GET /me fail | toast LOAD_FAIL, skeleton หาย |
| ออกกลางกรอกรหัส | UnsavedChangesGuard confirm |
| SSO-only user | change password อาจถูก backend ปฏิเสธ |

---

## 6. ฟอร์ม / Validation

| Field | Rule |
|-------|------|
| `oldPassword` | required |
| `newPassword` | required, minLength 8 |
| `confirmPassword` | required, ต้องตรง newPassword |

---

## 7. API / Services

| การกระทำ | Method | Endpoint | Service |
|----------|--------|----------|---------|
| Current user | GET | `/api/v1/auth/me` | `AuthService.getMe` |
| Change password | POST | `/api/v1/auth/change-password` | `AuthService.changePassword` |

Body: `{ old_password, new_password }`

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
| `PROFILE.*` | `TITLE`, `USER_INFO`, `CHANGE_PASSWORD`, `PASSWORD_CHANGED` |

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
| `profile.png` | 1440×900 | tenant `/app/profile` (Hub id เดียว) |

Superadmin UI เหมือนกัน — ไม่แคปซ้ำ

---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| ครอบคลุม user journey ที่กำหนด | ☐ | self-service password |
| UX ชัด / ภาษาไทยครบ key หลัก | ☐ | |
| ใช้งานได้ end-to-end | ☐ | |
| Mobile layout ไม่แตก | ☐ | |
| ไม่มี error ใน console ขณะใช้งานปกติ | ☐ | |

---

## 14. Known gaps / backlog

- ไม่แก้ display name / avatar
- ไม่มี 2FA settings ที่นี่ (ดู Settings → Security สำหรับ session policy)
