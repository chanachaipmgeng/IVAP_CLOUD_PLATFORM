# Settings — API Keys — `settings-api-keys`

**อัปเดต:** 2026-06-16  
**Product Hub:** ยังไม่มี SCREENS entry · Snapshot: optional `settings-api-keys.png`  
**Route:** `/app/settings/api-keys` · **Priority:** P1

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `settings-api-keys` |
| **Layout shell** | `SettingsLayoutComponent` |
| **Component** | `settings-api-keys.component.ts` |
| **State** | `SettingsPageService` (apiKeys, newKeyForm) |
| **Dialog** | `ApiKeyCreatedDialogComponent` (lazy) |
| **Guard** | `settingsPermissionGuard('settings:write')` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

สร้าง/เพิกถอน API keys สำหรับ integration ภายนอก (webhook clients, automation)

Secret แสดงครั้งเดียวตอนสร้าง — เก็บใน dialog `disableClose`

---

## 3. โครงสร้าง UI

```
SettingsSectionHeader + hint
create form (ivap-filter-toolbar):
  name, scopes (optional comma/space), Create button
table: name | prefix | scopes chips | last_used | created | revoke
empty / loading progress bar
```

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Create | submit | POST key → dialog แสดง full secret |
| Revoke | icon warn | ConfirmDialog → PATCH revoke |
| Load | init | GET list (ถ้า canManageApiKeys) |

---

## 5. User flows

1. Settings → API Keys
2. ใส่ชื่อ "LINE webhook", scopes `events:read`
3. Create → copy secret จาก dialog
4. Revoke key เก่าเมื่อ rotate

---

## 6. ฟอร์ม / Validation

| Field | Rule |
|-------|------|
| `name` | required trim |
| `scopesText` | optional, split `[\s,]+` |

---

## 7. API / Services

| การกระทำ | Method | Endpoint | Service |
|----------|--------|----------|---------|
| List | GET | `/api/v1/api-keys` | `ApiKeyService.list` |
| Create | POST | `/api/v1/api-keys` | `ApiKeyService.create` |
| Revoke | DELETE/PATCH | `/api/v1/api-keys/{id}` | `ApiKeyService.revoke` |

---

## 8. Guards / Redirects

| เงื่อนไข | ปลายทาง |
|----------|---------|
| ไม่มี `settings:write` | nav ซ่อน |

---

## 9. Feature flags

*(ไม่มี)*

---

## 10. i18n

| Prefix | ตัวอย่าง key |
|--------|-------------|
| `SETTINGS.*` | `API_KEYS_TAB`, `CREATE_KEY`, `REVOKE_TOOLTIP` |
| `TOAST.*` | `API_KEY_NAME_REQUIRED`, `API_KEY_REVOKED` |

---

## 11. Responsive

create form stack บน mobile (`flex-col sm:flex-row`)

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `settings-api-keys.png` | ~1184×814 (#main-content) | — |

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

- ยังไม่มี Hub id
- ไม่มี UI edit scopes หลังสร้าง — ต้อง revoke + สร้างใหม่
