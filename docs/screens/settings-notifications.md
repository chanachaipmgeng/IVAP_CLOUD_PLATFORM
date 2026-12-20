# Settings — แจ้งเตือน — `settings-notifications`

**อัปเดต:** 2026-12-20  
**Product Hub:** [`settings-notifications`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/settings-notifications.png`  
**Route:** `/app/settings/notifications` · **PPE P0:** ขั้นที่ 6

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `settings-notifications` |
| **Route** | `/app/settings/notifications` |
| **Role** | `tenant` |
| **Priority** | **P0** |
| **Layout shell** | Settings hub — `SettingsLayoutComponent` + section rail |
| **Component หลัก** | `settings-notifications.component.ts` |
| **State** | `SettingsPageService` (shared กับ settings อื่น) |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

ตั้งค่าช่องทางแจ้งเตือนเมื่อมีเหตุการณ์ PPE ใหม่ — LINE, Webhook, Email ฯลฯ และ **ทดสอบส่งจริง** ก่อน go-live

**PPE go-live:** ต้อง test send ผ่านอย่างน้อย 1 ช่องทางที่ลูกค้าใช้ (มัก LINE หรือ Email ในไทย)

---

## 3. โครงสร้าง UI

```
app-settings-section-header
warning banner (ถ้าไม่มี LINE token และ webhook)
ivap-panel form:
  notification_enabled (master toggle)
  line_notify_token
  webhook_url
  email_alerts_enabled + email_recipients
  ปุ่ม Save
test channels section:
  ปุ่มทดสอบ line | webhook | telegram | discord | email
per-device sound panel:
  enable + volume (localStorage ของเบราว์เซอร์นี้)
tenant sound registry panel:
  default sound + custom upload
  default toast duration (วินาที, 3–30)
  แถวต่อชนิดอีเวนต์: เสียง + ระยะเวลา toast (ว่าง = ใช้ค่าเริ่มต้น)
Settings nav rail (ซ้าย) — รายการอื่นตาม RBAC
```

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Master toggle | เปิด/ปิด | `notification_enabled` |
| Save | submit | PUT `/settings/notifications` |
| Test LINE | คลิก | `POST /settings/test-notification` channel=line |
| Test Email | คลิก | ต้องเปิด email + recipients |
| Email toggle | ปิด | recipients readonly + hint |
| Default / per-type sound | เลือก | PUT `/settings/sound-registry` |
| Default toast seconds | blur / Enter | PUT `toast_seconds` (3–30) |
| Per-type toast seconds | blur / Enter | PUT `toast_by_type`; ว่างส่ง `null` เพื่อลบ override |

---

## 5. User flows

### PPE happy path

1. Sidebar **Settings** → **แจ้งเตือน** (default redirect `/app/settings` → notifications)
2. วาง LINE Notify token หรือ webhook URL
3. เปิด master toggle → Save
4. กด **ทดสอบส่ง** ช่องทางที่ตั้ง → toast success
5. สร้าง event PPE จริง → ตรวจว่าแจ้งเตือนถึงลูกค้า

### Edge cases

| กรณี | พฤติกรรม |
|------|----------|
| ไม่มี channel | แบนเนอร์ warning สีส้ม |
| SMTP ปิด (dev) | email test fail — hint ใน UI (ui-audit r1) |
| ไม่มี settings:write | ปุ่ม disabled ตาม RBAC |
| Test ขณะ saving | spinner `testNotifying()` |

---

## 6. ฟอร์ม / Validation

`SettingsPageService.notificationForm`:

| Field | หมายเหตุ |
|-------|----------|
| line_notify_token | optional แต่ควรมีอย่างน้อย 1 channel; ว่าง → ส่ง `null` |
| webhook_url | optional; ว่าง → ส่ง `null` |
| notification_enabled | master |
| email_alerts_enabled | toggle |
| email_recipients | comma-separated; ว่าง = `[]` ใน DB |
| telegram_bot_token / telegram_chat_id | ว่างทั้งคู่ → ส่ง `telegram: null` |
| discord_webhook_url | ว่าง → `discord_webhook_url: null` |

Save สร้าง `notification_channels` จากฟอร์ม — **ไม่** merge `prevCh` แบบ partial; backend pop key เมื่อ value เป็น `null`

---

## 7. API / Services

| การกระทำ | Endpoint | Service |
|----------|----------|---------|
| Load settings | GET `/api/v1/settings` | `SettingsPageService.load` |
| Save | PUT `/api/v1/settings/notifications` | `SettingsPageService.saveNotifications` |
| Test send | POST `/api/v1/settings/test-notification` | `SettingService.testNotification` |
| Load sound registry | GET `/api/v1/settings/sound-registry` | `AlertSoundService.loadRegistry` — ผู้ใช้ที่ล็อกอินอ่านได้ |
| Save sound / toast | PUT `/api/v1/settings/sound-registry` | ต้องมี `settings:write`; ส่งเฉพาะฟิลด์ที่เปลี่ยน |

GET คืน `toast_seconds` (ค่าเริ่ม 9) และ `toast_by_type`. Toast ตรวจจับใช้ override ของชนิดอีเวนต์ แล้วค่าเริ่มของ tenant แล้ว 9 วินาที. Toast อื่น เช่น error / login ไม่ใช้ค่านี้.

Body test: `{ channel: 'line' | 'webhook' | 'email' | ... }`

---

## 8. Guards / Redirects

Settings routes + RBAC บาง section  
Default: `/app/settings` → `notifications`

---

## 9. Feature flags

ไม่มี flag ปิดหน้า notifications — integration แยก route

---

## 10. i18n

`SETTINGS.*` — `NOTIFICATIONS`, `LINE_TOKEN`, `TEST_CHANNELS`, `NOTIF_CHANNEL_REQUIRED_*`, `SOUND_*`, `TOAST_*`

---

## 11. Responsive

Form full width; test buttons wrap; settings rail collapse บนมือถือ (settings shell)

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `settings-notifications.png` | ~1184×814 (#main-content) | — |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist (PPE P0)

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Save settings | ☑ | |
| Test send อย่างน้อย 1 channel | ☐ | ต้อง env จริง |
| Warning banner เมื่อไม่มี channel | ☑ | |
| Email hint SMTP | ☑ | ui-audit |
| ภาษาไทย | ☑ | |
| Nav gap ระหว่างรายการ | ☑ | settings-nav |

---

## 14. Known gaps / backlog

- Telegram/Discord ตั้งใน UI แล้ว — ทดสอบ `POST /settings/test-notification` หลัง save/เคลียร์
- Production checklist: LINE token ลูกค้า — ดู [ops-go-live-checklist.md](../ops-go-live-checklist.md) · [สถานะงานที่เหลือ.md](../สถานะงานที่เหลือ.md)
