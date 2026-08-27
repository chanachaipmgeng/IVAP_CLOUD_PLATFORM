# Settings — Security / Session — `settings-security`

**อัปเดต:** 2026-06-16  
**Product Hub:** ยังไม่มี SCREENS entry · Snapshot: optional `settings-security.png`  
**Route:** `/app/settings/security` · **Priority:** P1

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `settings-security` |
| **Layout shell** | `SettingsLayoutComponent` |
| **Component** | `settings-security.component.ts` |
| **State** | `SettingsPageService.sessionForm` |
| **Guard** | `settingsPermissionGuard('settings:write')` |

Nav: แสดงเมื่อ `SettingsPageService.canManageApiKeys()` (= `settings:write`)

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

กำหนด session idle policy ต่อ tenant — timeout และ lead time ก่อน logout อัตโนมัติ

แสดง read-only ข้อมูล platform JWT (access token TTL, refresh token on/off)

---

## 3. โครงสร้าง UI

```
SettingsSectionHeader (SECURITY_TAB + SECURITY_SUBTITLE)
ivap-panel form max-w-lg:
  info panel: ACCESS_TOKEN_TTL, REFRESH_TOKEN_ENABLED/DISABLED
  idle_timeout_minutes (5–480)
  idle_warning_lead_minutes (1–60)
  Save → page.saveSessionPolicy()
```

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Idle fields | edit | dirty |
| Save | submit | PUT session-policy + `SessionPolicyService.refresh()` |
| Platform TTL | read-only | จาก `SystemFeaturesService` |

---

## 5. User flows

1. Company admin → Settings → Security
2. ตั้ง idle 30 นาที, warning 2 นาทีก่อน
3. Save → client session policy อัปเดตทันที

---

## 6. ฟอร์ม / Validation

| Field | Rule |
|-------|------|
| `idle_timeout_minutes` | min 5 max 480 |
| `idle_warning_lead_minutes` | min 1 max 60 |

Default จาก `/system/features` ถ้า tenant ยังไม่เคยตั้ง

---

## 7. API / Services

| การกระทำ | Method | Endpoint |
|----------|--------|----------|
| Load settings | GET | `/api/v1/settings` |
| Save session | PUT | `/api/v1/settings/session-policy` |
| Platform features | GET | `/api/v1/system/features` |

---

## 8. Guards / Redirects

| เงื่อนไข | ปลายทาง |
|----------|---------|
| ไม่มี `settings:write` | guard block / nav ซ่อน |
| dirty | UnsavedChangesGuard |

---

## 9. Feature flags

| Flag | ผลต่อ UI |
|------|----------|
| `refresh_token_enabled` | ข้อความใน info panel |

---

## 10. i18n

| Prefix | ตัวอย่าง key |
|--------|-------------|
| `SETTINGS.*` | `SECURITY_TAB`, `IDLE_TIMEOUT_MINUTES`, `SAVE_SESSION_POLICY` |

---

## 11. Responsive

form `max-w-lg` — อ่านง่ายบน mobile

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `settings-security.png` | ~1184×814 (#main-content) | — |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| ครอบคลุม user journey ที่กำหนด | ☐ | |
| UX ชัด / ภาษาไทยครบ key หลัก | ☐ | |
| ใช้งานได้ end-to-end | ☐ | |
| Mobile layout ไม่แตก | ☐ | |
| ไม่มี error ใน console ขณะใช้งานปกติ | ☐ | |

---

## 14. Known gaps / backlog

- ยังไม่มี Hub snapshot
- SSO / MFA ไม่ตั้งที่นี่
