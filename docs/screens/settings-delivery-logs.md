# Settings — Delivery Logs — `settings-delivery-logs`

**อัปเดต:** 2026-06-16  
**Product Hub:** ยังไม่มี SCREENS entry · Snapshot: optional `settings-delivery-logs.png`  
**Route:** `/app/settings/delivery-logs` · **Priority:** P2

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `settings-delivery-logs` |
| **Layout shell** | `SettingsLayoutComponent` |
| **Component** | `settings-delivery-logs.component.ts` → `NotificationLogsPanelComponent` |
| **Guard** | `settingsPermissionGuard('settings:write')` |

Nav: enterprise group (`canManageEnterprise`)

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

ดูประวัติการส่งแจ้งเตือน outbound — LINE, webhook, email, Telegram, Discord

ใช้ debug หลังตั้ง Notifications หรือ Data Integration

---

## 3. โครงสร้าง UI

```
NotificationLogsPanelComponent
  title + subtitle
  table: channel (icon) | status badge | details | timestamp
  empty state / initial progress bar
```

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Load | ngOnInit | GET deliveries limit 100 |
| Row detail | read-only | error_detail หรือ latency ms |

---

## 5. User flows

1. ส่ง test notification จาก Settings → Notifications
2. เปิด Delivery logs → ดู channel LINE status success + latency
3. ถ้า failed → อ่าน error_detail

---

## 6. ฟอร์ม / Validation

*(ไม่มี)*

---

## 7. API / Services

| การกระทำ | Method | Endpoint | Service |
|----------|--------|----------|---------|
| List | GET | `/api/v1/notification-deliveries` | `EnterpriseFeaturesService.getNotificationDeliveries` |

---

## 8. Guards / Redirects

| เงื่อนไข | ปลายทาง |
|----------|---------|
| ไม่ enterprise | nav ซ่อน |

---

## 9. Feature flags

เชื่อมกับ `data_integration` / notification channels

---

## 10. i18n

| Prefix | ตัวอย่าง key |
|--------|-------------|
| `NOTIFICATION_LOGS.*` | `TITLE`, `CHANNEL_line`, `STATUS_success`, `DELIVERED_LATENCY` |

---

## 11. Responsive

details column `truncate max-w-xs`

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `settings-delivery-logs.png` | ~1184×814 (#main-content) | — |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| ครอบคลุม user journey ที่กำหนด | ☐ | คู่กับ notifications test |
| UX ชัด / ภาษาไทยครบ key หลัก | ☐ | |
| ใช้งานได้ end-to-end | ☐ | |
| Mobile layout ไม่แตก | ☐ | |
| ไม่มี error ใน console ขณะใช้งานปกติ | ☐ | |

---

## 14. Known gaps / backlog

- ไม่มี filter/pagination UI — hard limit 100
- ยังไม่มี Hub id
