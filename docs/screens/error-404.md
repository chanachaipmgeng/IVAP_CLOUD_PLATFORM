# 404 Not Found — `error-404`

**อัปเดต:** 2026-06-16  
**Route:** `**` (wildcard) · **Priority:** P2  
**Product Hub:** [`error-404`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/error-404.png`

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `error-404` |
| **Role** | public (no auth required) |
| **Layout shell** | ไม่มี app shell — full-page centered |
| **Component** | `shared/components/error-pages/not-found.component.ts` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

แจ้ง URL ไม่พบ — ทางกลับ dashboard หรือ history back; auto-redirect 10s

---

## 3. โครงสร้าง UI

```
full-screen centered
404 display typography + glow
title + message (i18n)
buttons: Go to Dashboard (primary), Go Back (stroked)
countdown auto-redirect 10s → /app/dashboard
```

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Go Home | ปุ่ม | `/app/dashboard` |
| Go Back | ปุ่ม | `window.history.back()` |
| Timer | 10s | auto navigate dashboard |

---

## 5. User flows

User พิมพ์ URL ผิด → 404 → กด home หรือรอ redirect

---

## 6. ฟอร์ม / Validation

—

---

## 7. API / Services

ไม่มี — static route

---

## 8. Guards / Redirects

Angular `**` catch-all ใน `app.routes.ts`

---

## 9. Feature flags

—

---

## 10. i18n

Prefix `ERROR.NOT_FOUND_*`, `ERROR.GO_HOME`, `ERROR.GO_BACK`  
Countdown text ยัง EN hardcoded ใน template

---

## 11. Responsive

Buttons stack บน mobile

---

## 12. Screenshots

| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `error-404.png` | 1440×900 | wildcard route — full-page centered |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Wildcard route | ☑ | |
| i18n title | ☑ | |
| Auto redirect | ☑ | 10s |

---

## 14. Known gaps / backlog

- Countdown message ไม่ i18n
- Logged-in superadmin อาจอยากกลับ `/superadmin` — ปุ่มชี้ dashboard เท่านั้น
