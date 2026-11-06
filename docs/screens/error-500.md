# 500 Server Error — `error-500`

**อัปเดต:** 2026-06-16  
**Route:** `/error/500` · **Priority:** P2  
**Product Hub:** [`error-500`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/error-500.png`

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `error-500` |
| **Component** | `server-error.component.ts` |
| **Trigger** | `error.interceptor` / global handler navigate |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

แจ้ง server error — retry reload หรือกลับ dashboard

---

## 3. โครงสร้าง UI

```
full-screen centered, red accent
500 typography + dns icon (pulse)
title + message
Try Again (reload) | Go to Dashboard
```

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Try Again | ปุ่ม | `window.location.reload()` |
| Go Home | link | `/app/dashboard` |

---

## 5. User flows

API 500 จาก interceptor → user ถูกพามาหน้านี้ → retry

---

## 6–9. ฟอร์ม / API / Guards / Flags

Static — ไม่เรียก API บนหน้า

---

## 10. i18n

`ERROR.SERVER_TITLE`, `ERROR.SERVER_MESSAGE`, `ERROR.RETRY`

---

## 11. Responsive

Button stack mobile

---

## 12. Screenshots

| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `error-500.png` | 1440×900 | full-page centered, ไม่มี app shell |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Route | ☑ | |
| Reload action | ☑ | |

---

## 14. Known gaps / backlog

- ไม่แสดง error id / support reference
- Toastr อาจแสดงก่อน redirect — ซ้ำซ้อนได้
