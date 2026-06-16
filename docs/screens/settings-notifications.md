# Settings — แจ้งเตือน — `settings-notifications`

**อัปเดต:** 2026-06-16  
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
Settings nav rail (ซ้าย) — รายการอื่นตาม RBAC
```

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Master toggle | เปิด/ปิด | `notification_enabled` |
| Save | submit | PATCH company settings |
| Test LINE | คลิก | `POST /settings/test-notification` channel=line |
| Test Email | คลิก | ต้องเปิด email + recipients |
| Email toggle | ปิด | recipients readonly + hint |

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
| line_notify_token | optional แต่ควรมีอย่างน้อย 1 channel |
| webhook_url | optional |
| notification_enabled | master |
| email_alerts_enabled | toggle |
| email_recipients | comma-separated, readonly เมื่อ email off |

Save รวม `notification_channels` object merge

---

## 7. API / Services

| การกระทำ | Endpoint | Service |
|----------|----------|---------|
| Load settings | GET `/api/v1/settings` | `SettingsPageService.load` |
| Save | PATCH settings | `SettingsPageService.saveNotifications` |
| Test send | POST `/api/v1/settings/test-notification` | `SettingService.testNotification` |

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

`SETTINGS.*` — `NOTIFICATIONS`, `LINE_TOKEN`, `TEST_CHANNELS`, `NOTIF_CHANNEL_REQUIRED_*`

---

## 11. Responsive

Form full width; test buttons wrap; settings rail collapse บนมือถือ (settings shell)

---

## 12. Screenshots

`settings-notifications.png`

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

- Telegram/Discord ต้องตั้งค่าเพิ่มใน backend/env
- Production checklist: LINE token ลูกค้า — ดู [checklist-ก่อนลูกค้าเจ้าแรก-SaaS-PPE.md](../checklist-ก่อนลูกค้าเจ้าแรก-SaaS-PPE.md)
