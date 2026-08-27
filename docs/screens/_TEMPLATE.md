# {title} — `{id}`

**อัปเดต:** {YYYY-MM-DD}  
**Product Hub:** [`{id}`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/{id}.png`

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `{id}` |
| **Route** | `{route}` |
| **Role** | `{role}` — public / tenant / superadmin |
| **Priority** | P0 / P1 / P2 |
| **Auth** | ต้อง login หรือไม่ |
| **Layout shell** | ไม่มี / tenant-layout / auth-shell / landing-page |
| **Component หลัก** | `{path/to/component.ts}` |
| **Guard** | — |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

{อธิบายว่าหน้านี้มีไว้ทำอะไร ใครใช้}

---

## 3. โครงสร้าง UI

```
{component tree หรือ section diagram}
```

| Section | Component / องค์ประกอบ | หมายเหตุ |
|---------|-------------------------|----------|
| | | |

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| | | |

---

## 5. User flows

### Happy path

1. …

### Edge cases

| กรณี | พฤติกรรมที่คาดหวัง |
|------|-------------------|
| | |

---

## 6. ฟอร์ม / Validation

| Field | Rule | Disabled / Submit |
|-------|------|-------------------|
| | | |

*(ข้ามได้ถ้าหน้าไม่มีฟอร์ม)*

---

## 7. API / Services

| การกระทำ | Method | Endpoint | Service |
|----------|--------|----------|---------|
| | | | |

---

## 8. Guards / Redirects

| เงื่อนไข | ปลายทาง |
|----------|---------|
| | |

---

## 9. Feature flags

| Flag / เงื่อนไข | ผลต่อ UI |
|-----------------|----------|
| | |

---

## 10. i18n

| Prefix | ตัวอย่าง key |
|--------|-------------|
| | |

---

## 11. Responsive

| Breakpoint | พฤติกรรม |
|------------|----------|
| Desktop (≥1024px) | |
| Tablet | |
| Mobile (≤639px) | |

---

## 12. Screenshots

| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `{id}.png` | ~1184×814 (content `#main-content`) หรือ 1440×900 (public) | ธีม: สคริปต์ default **dark** · ชุดใน repo **light** (`-Light`) |
| `{id}-mobile.png` | 390×844 | optional |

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
| Layout OK (H11–H14 — `.ivap-page-stack`, `.ivap-panel-body`) | ☐ | `node frontend/scripts/layout-audit.mjs` |

---

## 14. Known gaps / backlog

- …
