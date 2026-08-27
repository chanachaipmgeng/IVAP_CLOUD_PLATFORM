# SSO Callback — `sso-complete`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`sso-complete`](../product-hub/ivap-product-overview.html#screens) · Snapshot: *transient — placeholder ได้*

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `sso-complete` |
| **Route** | `/auth/sso-complete` |
| **Role** | `public` |
| **Priority** | P2 |
| **Auth** | รับ token จาก query แล้ว login ทันที |
| **Layout shell** | minimal — ไม่มี auth-wrapper |
| **Component หลัก** | `frontend/apps/frontend/src/app/features/auth/sso-complete.component.ts` |
| **Guard** | ไม่มี |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

หน้า **transition** หลัง IdP redirect กลับจาก API — รับ `access_token` (+ optional `refresh_token`) จาก query string, บันทึก session, redirect ไป home ตาม role

**ผู้ใช้เป้าหมาย:** ผู้ใช้ enterprise ที่ login ผ่าน SSO (OIDC)

**ไม่ใช่หน้าที่ผู้ใช้ bookmark** — อยู่ชั่วคราว &lt;1 วินาที

---

## 3. โครงสร้าง UI

```
min-h-screen centered
├── @if error → error_outline icon + ข้อความ error
└── @else → spinner + AUTH.SSO_COMPLETING
```

ไม่มี navbar, ฟอร์ม, หรือ feature panel

---

## 4. การโต้ตอบ (Interactions)

ไม่มี interaction โดยผู้ใช้ — ทุกอย่างเกิดใน `ngOnInit`

| สถานะ | แสดง |
|-------|------|
| กำลังประมวลผล | Spinner + «กำลังเข้าสู่ระบบ…» |
| ไม่มี token | Error icon + redirect `/login` |
| สำเร็จ | redirect ทันที (ไม่เห็น UI นาน) |

---

## 5. User flows

### Happy path (SSO เปิดใช้)

1. ผู้ใช้กด SSO ใน `/login` → redirect IdP
2. IdP ยืนยัน → API `/auth/sso/callback` → redirect frontend พร้อม query:
   - `?access_token=...&refresh_token=...` (ชื่อ param ตาม `sso_service.frontend_success_redirect`)
3. `/auth/sso-complete` โหลด
4. `completeSsoLogin(token, remember=true, refresh)`
5. Toast success → `/app/dashboard` หรือ `/superadmin/companies`

### Edge cases

| กรณี | พฤติกรรม |
|------|----------|
| ไม่มี `access_token` | `AUTH.SSO_MISSING_TOKEN`, toast error, → `/login` |
| SSO ปิด (`sso_login` flag) | ไม่ถึงหน้านี้จาก flow ปกติ |
| Login page `?sso_error=` | แสดง error ที่ login ไม่ใช่หน้านี้ |

---

## 6. ฟอร์ม / Validation

ไม่มี

---

## 7. API / Services

| ขั้น | รายละเอียด |
|------|------------|
| IdP callback | `GET /api/v1/auth/sso/callback` (server-side) |
| Frontend complete | `AuthService.completeSsoLogin` — ไม่เรียก HTTP เพิ่ม |
| Token storage | `TokenService.saveToken` |
| Post-login | `systemFeatures.refresh`, `sessionPolicy.refresh`, `TokenRefreshService.start` |

Query params (frontend):

| Param | บังคับ |
|-------|--------|
| `access_token` | ใช่ |
| `refresh_token` | ไม่ |

---

## 8. Guards / Redirects

| เงื่อนไข | ปลายทาง |
|----------|---------|
| ไม่มี token | `/login` |
| success + superadmin | `/superadmin/companies` |
| success + อื่น | `/app/dashboard` |

---

## 9. Feature flags

| Flag | ผล |
|------|-----|
| `sso_login` (platform / tenant override) | ต้องเปิดถึงจะมี flow SSO จาก login |

Discover/start: `sso_service.sso_login_enabled()`

---

## 10. i18n

| Key | ใช้เมื่อ |
|-----|----------|
| `AUTH.SSO_COMPLETING` | loading |
| `AUTH.SSO_MISSING_TOKEN` | ไม่มี token |
| `TOAST.LOGIN_SUCCESS` | success toast |

---

## 11. Responsive

UI กึ่งกลางจอ — ใช้ได้ทุก viewport (ไม่มี layout ซับซ้อน)

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `sso-complete.png` | 1440×900 (manual) | **ยากต่อ automation** — หน้า redirect เร็ว; แคป loading state ด้วยมือหรือ devtools pause |
| — | — | ทางเลือก: ใช้ placeholder ใน Product Hub |

---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Flow SSO end-to-end (env ที่เปิด IdP) | ☐ | ต้อง staging + IdP |
| Missing token → login | ☑ | จากโค้ด |
| Token save + redirect role | ☑ | จากโค้ด |
| ไม่ค้าง spinner ถาวร | ☑ | redirect ใน ngOnInit |

---

## 14. Known gaps / backlog

- ไม่มี stable snapshot ใน capture script (transient page)
- Error จาก IdP ไปที่ `/login?sso_error=` แทนหน้านี้ — บันทึกใน [login.md](./login.md)
- พิจารณา e2e test ด้วย mock redirect URL ใน CI
