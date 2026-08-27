# AI Studio — Drift Alerts — `ai-studio-drift-alerts`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`ai-studio-drift-alerts`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/ai-studio-drift-alerts.png`  
**Route:** `/app/ai-studio/drift-alerts` · **Priority:** P2

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `ai-studio-drift-alerts` |
| **Layout shell** | `AiStudioLayoutComponent` + `app-ai-studio-nav` |
| **Component** | `drift-alerts/drift-alerts.component.ts` |
| **Guard** | `aiStudioFeatureGuard` + tenant auth |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

ติดตาม model drift / metric anomaly ต่อ pipeline — acknowledge และ resolve workflow

Enterprise MLOps — หลัง deploy model ใหม่บนสนามจริง

---

## 3. โครงสร้าง UI

```
AiStudioSectionHeader
loading → skeleton table
empty → EmptyState (trending_down)
table:
  pipeline_id (8 char) | alert_type badge | metric + value | detected | actions
actions: Acknowledge (open) → Resolve (acknowledged) → Resolved label
```

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Acknowledge | click | PUT `.../acknowledge` → reload |
| Resolve | click | PUT `.../resolve` → reload |
| Load | ngOnInit | GET drift-alerts |

---

## 5. User flows

1. AI Studio → Drift alerts
2. เห็น alert `open` สำหรับ pipeline PPE
3. Acknowledge → Resolve หลังตรวจสอบ retrain

---

## 6. ฟอร์ม / Validation

*(ไม่มี)*

---

## 7. API / Services

| การกระทำ | Method | Endpoint | Service |
|----------|--------|----------|---------|
| List | GET | `/api/v1/drift-alerts` | `EnterpriseFeaturesService.getDriftAlerts` |
| Acknowledge | PUT | `/api/v1/drift-alerts/{id}/acknowledge` | `acknowledgeDriftAlert` |
| Resolve | PUT | `/api/v1/drift-alerts/{id}/resolve` | `resolveDriftAlert` |

---

## 8. Guards / Redirects

| เงื่อนไข | ปลายทาง |
|----------|---------|
| AI Studio feature off | guard block |

---

## 9. Feature flags

| Flag | ผลต่อ UI |
|------|----------|
| AI Studio enable | `aiStudioFeatureGuard` |

---

## 10. i18n

| Prefix | ตัวอย่าง key |
|--------|-------------|
| `DRIFT_ALERTS.*` | `TITLE`, `ACKNOWLEDGE`, `RESOLVE`, `EMPTY_TITLE` |
| `NAV.DRIFT_ALERTS` | sidebar |

---

## 11. Responsive

table horizontal scroll mobile

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `ai-studio-drift-alerts.png` | ~1184×814 (#main-content) | — |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| ครอบคลุม user journey ที่กำหนด | ☐ | |
| UX ชัด / ภาษาไทยครบ key หลัก | ☐ | |
| ใช้งานได้ end-to-end | ☐ | ต้องมี drift data |
| Mobile layout ไม่แตก | ☐ | |
| ไม่มี error ใน console ขณะใช้งานปกติ | ☐ | |

---

## 14. Known gaps / backlog

- ยังไม่มี Hub id / nav ใน Product Hub SCREENS
- ไม่มี deep link ไป pipeline จากแถว
