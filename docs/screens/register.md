# ขอสิทธิ์ใช้งาน — `register`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`register`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/register.png`

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `register` |
| **Route** | `/register` |
| **Role** | `public` |
| **Priority** | P2 |
| **Auth** | ไม่ต้อง login |
| **Layout shell** | `auth-wrapper` (เหมือน login) |
| **Component หลัก** | `frontend/apps/frontend/src/app/features/auth/register.component.ts` |
| **Guard** | ไม่มี |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

ให้องค์กรที่ยังไม่มี tenant ส่ง **คำขอเข้าใช้งาน** (access request) — ไม่ใช่การสร้างบัญชีทันที แต่ส่งข้อมูลให้ platform admin ตรวจสอบ

**ผู้ใช้เป้าหมาย:** prospect, ผู้ประสานงาน IT/ความปลอดภัยที่ต้องการ demo หรือ trial

**CTA จาก:** landing header/footer, login footer

---

## 3. โครงสร้าง UI

```
auth-wrapper
├── app-auth-feature-panel     (≥1024px)
└── form-panel
    ├── app-auth-toolbar [showBackToLogin]=true
    ├── logo-section           (app_registration icon)
    ├── @if submitted → success-panel
    └── @else auth-form-card
        └── form: full_name, email, company_name, phone?, message?
```

| Section | รายละเอียด |
|---------|------------|
| Toolbar | ลิงก์กลับ login, ภาษา, ธีม |
| ฟอร์ม | 5 ช่อง — 2 optional (phone, message) |
| Success | ไอคอน mark_email_read + ข้อความ + ปุ่มกลับ login |

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| ช่อง required | พิมพ์ | validate minLength 2 (name, company) / email |
| phone, message | optional | trim แล้วส่ง undefined ถ้าว่าง |
| Submit | ส่งฟอร์ม | `POST /auth/access-request` |
| Success state | แสดงหลัง 202 | ซ่อนฟอร์ม, แสดง success-panel |
| กลับ login | ลิงก์ toolbar / footer / success | `/login` |

---

## 5. User flows

### Happy path

1. เปิด `/register` จาก landing หรือ login
2. กรอกชื่อ, อีเมล, ชื่อบริษัท (บังคับ)
3. Submit → toast success → แสดง success-panel
4. คลิกกลับ login

### Edge cases

| กรณี | พฤติกรรมที่คาดหวัง |
|------|-------------------|
| ฟอร์ม invalid | Submit disabled; `markAllAsTouched` |
| API error | Toast `detail` / `message` / `AUTH.REGISTER_FAIL` |
| Rate limit (5/min) | 429 จาก backend |
| อีเมลซ้ำในระบบ | ขึ้นกับ `auth_public_service` — แสดงข้อความจาก API |

---

## 6. ฟอร์ม / Validation

| Field | Rule | Submit |
|-------|------|--------|
| `full_name` | required, minLength(2) | บังคับ |
| `email` | required, email | บังคับ |
| `company_name` | required, minLength(2) | บังคับ |
| `phone` | optional | trim → undefined ถ้าว่าง |
| `message` | optional textarea | trim → undefined ถ้าว่าง |

ปุ่ม: `[disabled]="loading() || form.invalid"`

---

## 7. API / Services

| การกระทำ | Method | Endpoint | Service |
|----------|--------|----------|---------|
| ขอสิทธิ์ | POST | `/api/v1/auth/access-request` | `AuthService.requestAccess` |

Body: `{ email, full_name, company_name, phone?, message? }`  
Response: `202` + `{ message }` (`AuthPublicMessageResponse`)

**หมายเหตุ:** `POST /auth/register` สร้าง user จริง — **superadmin only** ไม่ใช่หน้านี้

---

## 8. Guards / Redirects

ไม่มี guard — เปิดได้โดยไม่ login  
หลัง success ไม่ auto-redirect — ผู้ใช้กดกลับ login เอง

---

## 9. Feature flags

ไม่มี flag เฉพาะหน้า — endpoint public เปิดเสมอ (rate limit 5/min)

---

## 10. i18n

| Prefix | ตัวอย่าง key |
|--------|-------------|
| `AUTH.*` | `REGISTER_TITLE`, `FORM_REQUEST_ACCESS`, `REGISTER_FULL_NAME`, `REGISTER_COMPANY`, `REGISTER_SUCCESS`, `REGISTER_HINT`, `BACK_LOGIN` |
| `COMMON.ERROR` | toast error title |

---

## 11. Responsive

| Breakpoint | พฤติกรรม |
|------------|----------|
| ≥1024px | 2 คอลัมน์ + feature panel |
| &lt;1024px | ฟอร์มเต็มจอ (เหมือน login) |

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `register.png` | 1440×900 | สถานะฟอร์ม (ก่อน submit) |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| CTA จาก landing/login ถึง `/register` | ☑ | |
| Required fields block submit | ☑ | |
| Success state แสดงหลังส่งสำเร็จ | ☑ | |
| ข้อความ error อ่านได้ (ไม่ `[object Object]`) | ☑ | parse detail/message |
| ภาษาไทยครบ label หลัก | ☑ | |
| Mobile layout | ☑ | &lt;1024px |
| Light theme smoke | ☐ | |

---

## 14. Known gaps / backlog

- ไม่มีหน้า status ติดตามคำขอ (ผู้ใช้รอ admin ติดต่อกลับ)
- Backend บันทึก access request — UI ไม่แสดงเลข ticket/reference
