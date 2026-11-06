# 403 Forbidden — `error-403`

**อัปเดต:** 2026-06-16  
**Route:** `/error/403` · **Priority:** P2  
**Product Hub:** [`error-403`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/error-403.png`

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `error-403` |
| **Component** | `forbidden.component.ts` |
| **Trigger** | guards / RBAC redirect (manual navigate) |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

แจ้งไม่มีสิทธิ์เข้าหน้า — หลัง tenantGuard, settings guards, RBAC

---

## 3. โครงสร้าง UI

```
full-screen centered, orange accent
403 typography + lock icon
title + message
Go to Dashboard | Go Back (location.back)
```

ไม่มี auto-redirect (ต่างจาก 404)

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Go Home | link | `/app/dashboard` |
| Go Back | click | `Location.back()` |

---

## 5. User flows

User ไม่มี permission → navigate `/error/403` หรือ guard redirect

---

## 6–9. ฟอร์ม / API / Guards / Flags

Static page — ไม่มี API

---

## 10. i18n

`ERROR.FORBIDDEN_TITLE`, `ERROR.FORBIDDEN_MESSAGE`

---

## 11. Responsive

Same as 404 pattern

---

## 12. Screenshots

| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `error-403.png` | 1440×900 | full-page centered, ไม่มี app shell |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Route registered | ☑ | |
| M3 buttons | ☑ | stroked cancel pattern |

---

## 14. Known gaps / backlog

- Guards บางตัว redirect `/app/settings` แทน `/error/403`
- ไม่มีลิงก์ contact admin
