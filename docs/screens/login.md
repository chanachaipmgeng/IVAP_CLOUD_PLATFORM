# เข้าสู่ระบบ — `login`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`login`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/login.png`

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `login` |
| **Route** | `/login` |
| **Role** | `public` |
| **Priority** | **P0** — จุดเริ่ม user journey PPE (audit §I.1) |
| **Auth** | ไม่ต้อง login (public) |
| **Layout shell** | `auth-wrapper` — 2 คอลัมน์บน desktop |
| **Component หลัก** | `frontend/apps/frontend/src/app/features/auth/login.component.ts` |
| **Guard** | ไม่มี — เปิดได้ทุกคน |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

ให้ผู้ใช้ tenant หรือ superadmin **ยืนยันตัวตนด้วยอีเมล/รหัสผ่าน** (หรือ SSO เมื่อเปิดใช้) แล้ว redirect ไป home ตาม role

**ผู้ใช้เป้าหมาย:** company admin, operator, superadmin platform

---

## 3. โครงสร้าง UI

```
auth-wrapper
├── app-auth-feature-panel     (ซ้าย — ≥1024px เท่านั้น)
│   └── visual-panel: hero, stats, feature carousel (6 รายการ, auto-rotate 4.5s)
└── form-panel                 (ขวา / เต็มจอ mobile)
    ├── app-auth-toolbar       (ภาษา + ธีม)
    ├── status-bar             (SYSTEM_ONLINE + นาฬิกา)
    ├── logo-section           (IVAP VISION + tagline)
    ├── auth-form-card
    │   ├── form (email, password, remember)
    │   ├── submit button
    │   └── SSO block (conditional)
    ├── ลิงก์ register
    └── login-footer           (badges JWT / encrypted / RBAC)
```

| Section | Component | หมายเหตุ |
|---------|-----------|----------|
| Feature panel | `AuthFeaturePanelComponent` | 6 features: live, pipeline, face, alert, analytics, playback |
| Toolbar | `AuthToolbarComponent` | มุมขวาบน form panel |
| Fields | `AuthFieldComponent` | email + password แยก reusable |
| Form | `ReactiveFormsModule` | `login.component.html` |

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Email field | พิมพ์ | validation realtime; debounce 400ms → SSO discover (ถ้า flag เปิด) |
| Password field | พิมพ์ / toggle show | min 8 ตัวอักษร |
| Remember checkbox | toggle | ส่ง `remember` ไป `AuthService.login` |
| Submit «เข้าสู่ระบบ» | submit form | `POST /auth/login` — disabled ถ้า invalid หรือ loading |
| ลืมรหัสผ่าน | คลิก | `/forgot-password` |
| ขอสิทธิ์ | คลิก | `/register` |
| SSO ปุ่ม (ถ้ามี) | คลิก | redirect ไป IdP ผ่าน `startSsoLogin` |
| Feature carousel (panel ซ้าย) | คลิก item | ตั้ง `activeIndex`; auto-rotate ทุก 4.5s |
| Language / Theme | toolbar | เหมือนหน้าอื่นในแอป |

---

## 5. User flows

### Happy path — tenant

1. เปิด `/login`
2. กรอก email + password (≥8)
3. Submit → toast success → navigate `/app/dashboard`
4. ระบบ refresh `systemFeatures`, `sessionPolicy`, เริ่ม `TokenRefreshService`

### Happy path — superadmin

1. Login ด้วย `admin@ivap.io` (หรือ superadmin อื่น)
2. Redirect `/superadmin/companies`

### Edge cases

| กรณี | พฤติกรรมที่คาดหวัง |
|------|-------------------|
| อีเมล/รหัสผิด | Toast error — `detail` จาก API หรือข้อความ default |
| API 502/504 | `TOAST.LOGIN_FAIL_BAD_GATEWAY` |
| Network offline (status 0) | `TOAST.LOGIN_FAIL_NETWORK` |
| Form invalid | Submit disabled; `markAllAsTouched` ถ้ากด submit |
| Query `?sso_error=...` | Toastr error ตอน `ngOnInit` |
| SSO discover ไม่พบ provider | ไม่แสดงปุ่ม SSO (array ว่าง) |
| SSO flag ปิด | ไม่เรียก discover; ไม่แสดง SSO block |
| Remember = false | token ใน session storage (ตาม `TokenService`) |

---

## 6. ฟอร์ม / Validation

| Field | Rule | Submit |
|-------|------|--------|
| `email` | `required`, `Validators.email` | ต้อง valid |
| `password` | `required`, `minLength(8)` | ต้อง valid |
| `remember` | optional boolean | default `false` |

ปุ่ม submit: `[disabled]="loading() || form.invalid"` · แสดง spinner + `AUTH.AUTHENTICATING` ขณะ loading

---

## 7. API / Services

| การกระทำ | Method | Endpoint | Service |
|----------|--------|----------|---------|
| Login | POST | `/api/v1/auth/login` | `AuthService.login` |
| SSO discover | GET | `/api/v1/auth/sso/discover?email=` | `AuthService.discoverSsoProviders` |
| SSO start | GET (redirect) | `/api/v1/auth/sso/{id}/start` | `AuthService.startSsoLogin` |
| System features | GET | `/api/v1/system/features` | `SystemFeaturesService.ensureLoaded` |

**หมายเหตุ:** body login เป็น JSON `{ "email", "password" }` — **ไม่ใช่** form `username`/`password`

หลัง login สำเร็จ: `tokenService.saveToken`, `systemFeatures.refresh()`, `sessionPolicy.refresh()`, `TokenRefreshService.start()`

---

## 8. Guards / Redirects

| เงื่อนไข | ปลายทาง |
|----------|---------|
| Login สำเร็จ + role `superadmin` | `/superadmin/companies` |
| Login สำเร็จ + role อื่น | `/app/dashboard` |
| ไม่มี auto-redirect ถ้าเปิด `/login` ขณะ login อยู่แล้ว | (ไม่มี guard บังคับออก — พิจารณาเพิ่มในอนาคต) |

---

## 9. Feature flags

| Flag / เงื่อนไข | ผลต่อ UI |
|-----------------|----------|
| `systemFeatures.ssoLogin()` | แสดง SSO block + email debounce discover |
| Per-company `sso_login` override | มีผลหลัง login — discover ใช้ public/anonymous features ก่อน login |

SSO UI แสดงเมื่อ `ssoLogin()` และ (`ssoProviders().length` หรือ `ssoDiscovering()`)

---

## 10. i18n

| Prefix | ใช้ใน |
|--------|-------|
| `AUTH.*` | ฟอร์ม, hero panel, badges, SSO |
| `TOAST.LOGIN_*` | success / fail messages |
| `COMMON.THEME_TOGGLE` | toolbar |

ตัวอย่าง: `AUTH.FORM_SIGN_IN`, `AUTH.EMAIL_LABEL`, `AUTH.ACCESS_SYSTEM`, `AUTH.FORGOT_PASSWORD`, `AUTH.SSO_SIGN_IN_WITH`, `AUTH.FOOTER_SECURE`

---

## 11. Responsive

| Breakpoint | พฤติกรรม |
|------------|----------|
| Desktop (≥1024px) | 2 คอลัมน์: `auth-feature-panel` + form (`auth-shell.scss`) |
| Tablet / Mobile (&lt;1024px) | ซ่อน visual panel — form เต็มความกว้าง |
| Form container | `max-width: 360–400px` centered |

Styles: `auth-shell.scss`, `auth-page.scss`, `auth-feature-panel.component.scss`

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `login.png` | 1440×900 | viewport เต็ม — form + feature panel (ธีมตาม `-Light` / `IVAP_THEME`) |
| `login-mobile.png` | 390×844 | optional — form only |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Login tenant → dashboard | ☑ | `admin@acmemfg.com` |
| Login superadmin → companies | ☑ | `admin@ivap.io` |
| Error message ไม่เป็น `[object Object]` | ☑ | parse `err.error.detail` |
| Submit disabled จน form valid | ☑ | |
| ลิงก์ forgot / register ทำงาน | ☑ | |
| ภาษาไทยครบฟอร์มหลัก | ☑ | |
| Mobile layout อ่านง่าย (ไม่มี panel) | ☑ | &lt;1024px |
| SSO block (ถ้าเปิด flag) | ☐ | ทดสอบเมื่อ deploy SSO |
| Light theme smoke | ☐ | ก่อน go-live |

---

## 14. Known gaps / backlog

- ไม่มี guard redirect ออกจาก `/login` เมื่อ login อยู่แล้ว (อาจเห็นฟอร์มซ้ำ)
- SSO ต้องทดสอบบน env ที่เปิด IdP จริง
- UI audit มี route `login` ใน `ui-audit.mjs` แล้ว — ไม่รวม landing
