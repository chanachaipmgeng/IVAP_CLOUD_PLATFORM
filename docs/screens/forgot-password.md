# ลืมรหัสผ่าน — `forgot-password`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`forgot-password`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/forgot-password.png`

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `forgot-password` |
| **Route** | `/forgot-password` |
| **Role** | `public` |
| **Priority** | **P1** |
| **Auth** | ไม่ต้อง login |
| **Layout shell** | `auth-wrapper` |
| **Component หลัก** | `frontend/apps/frontend/src/app/features/auth/forgot-password.component.ts` |
| **Guard** | ไม่มี |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

ให้ผู้ใช้ที่ลืมรหัสส่ง **คำขอ reset password** ด้วยอีเมล — backend ตอบแบบ generic (ไม่เปิดเผยว่ามีอีเมลในระบบหรือไม่)

**ผู้ใช้เป้าหมาย:** tenant user, company admin ที่ลืมรหัส

**เข้าจาก:** ลิงก์ «ลืมรหัสผ่าน?» ในหน้า login

---

## 3. โครงสร้าง UI

```
auth-wrapper
├── app-auth-feature-panel
└── form-panel
    ├── app-auth-toolbar [showBackToLogin]=true
    ├── logo-section           (lock_reset icon)
    ├── @if submitted → success-panel (check_circle + lastMessage)
    └── @else auth-form-card
        └── form: email only
```

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Email | พิมพ์ | required + email format |
| Submit | ส่ง | `POST /auth/forgot-password` |
| Success | หลัง 202 | แสดง `lastMessage()` จาก API หรือ fallback i18n |
| กลับ login | ลิงก์ | `/login` |

---

## 5. User flows

### Happy path

1. จาก `/login` คลิก «ลืมรหัสผ่าน?»
2. กรอกอีเมล → Submit
3. Toast success + success-panel พร้อมข้อความ generic
4. กลับ login

### Edge cases

| กรณี | พฤติกรรมที่คาดหวัง |
|------|-------------------|
| อีเมลไม่มีในระบบ | Backend ยังคืน success generic (security) |
| อีเมล invalid | Submit disabled / validation error |
| API error | Toast error + ไม่เปลี่ยนเป็น submitted |
| Rate limit 5/min | 429 |

---

## 6. ฟอร์ม / Validation

| Field | Rule | Submit |
|-------|------|--------|
| `email` | required, email | บังคับ |

ปุ่ม: `[disabled]="loading() || form.invalid"`

---

## 7. API / Services

| การกระทำ | Method | Endpoint | Service |
|----------|--------|----------|---------|
| ขอ reset | POST | `/api/v1/auth/forgot-password` | `AuthService.forgotPassword` |

Body: `{ email }`  
Response: `202` + `{ message }` — ข้อความ generic เสมอ

Backend: `auth_public_service.submit_forgot_password` — ไม่ leak ว่ามี user หรือไม่

---

## 8. Guards / Redirects

ไม่มี — public route

---

## 9. Feature flags

ไม่มี flag เฉพาะหน้า

---

## 10. i18n

| Prefix | ตัวอย่าง key |
|--------|-------------|
| `AUTH.*` | `FORGOT_TITLE`, `FORGOT_SUBTITLE`, `FORM_RESET_PASSWORD`, `FORGOT_HINT`, `FORGOT_SUCCESS`, `FORGOT_SUCCESS_TITLE`, `BACK_LOGIN` |

---

## 11. Responsive

เหมือน login/register — panel ซ้าย ≥1024px, mobile ฟอร์มเต็มจอ

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `forgot-password.png` | 1440×900 | สถานะฟอร์ม |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| ลิงก์จาก login ทำงาน | ☑ | `routerLink="/forgot-password"` |
| Submit + success flow | ☑ | |
| ไม่ leak email existence | ☑ | backend design |
| Error message ชัด | ☑ | |
| ภาษาไทย | ☑ | |
| Mobile | ☑ | |
| Light theme | ☐ | |

---

## 14. Known gaps / backlog

- ไม่มีหน้า «ตั้งรหัสใหม่» ด้วย token จากอีเมลใน frontend (ถ้ามี reset link อาจเป็น route แยกในอนาคต)
- SMTP ต้องตั้งใน production ถึงจะส่งอีเมลจริง — ดู Settings notifications / env
