# กล้อง — Health — `cameras-health`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`cameras-health`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/cameras-health.png`  
**Priority:** **P1**

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `cameras-health` |
| **Route** | `/app/cameras/health` |
| **Role** | `tenant` |
| **Layout shell** | `CamerasLayoutComponent` + `CamerasNavComponent` (list / health) |
| **Component หลัก** | `frontend/apps/frontend/src/app/features/cameras/camera-health.component.ts` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

NOC heatmap สถานะกล้อง — FPS, blur, brightness, event count ย้อนหลัง 24h

**PPE:** ตรวจกล้อง site ก่อน go-live — FPS ต่ำ / blur สูง = สัญญาณมีปัญหา

---

## 3. โครงสร้าง UI

```
CamerasLayoutComponent + nav rail
CameraHealthComponent
├── skeleton / empty-state
├── app-kpi-grid (3): cameras, avg FPS, total events
└── mat-table: camera, fps, blur_score, brightness, events
```

FPS &lt; 10 แสดงสีแดง

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Nav List | คลิก | `/app/cameras/list` |
| ตาราง | read-only | ไม่มี row action |

---

## 5. User flows

### Happy path

1. Cameras → Health tab
2. ดู KPI สรุป + ตาราง per camera
3. ระบุกล้อง FPS ต่ำ → ไปแก้ที่ list / RTSP

### Edge cases

| กรณี | พฤติกรรม |
|------|----------|
| ไม่มีข้อมูล health | empty state |
| API error | empty list (silent) |

---

## 6. ฟอร์ม / Validation

ไม่มีฟอร์ม

---

## 7. API / Services

| การกระทำ | Endpoint | Service |
|----------|----------|---------|
| Health metrics | GET enterprise camera health (24h) | `EnterpriseFeaturesService.getCameraHealth(24)` |

---

## 8. Guards / Redirects

`/app/cameras` → redirect `list`; health เป็น sibling ภายใต้ layout

---

## 9. Feature flags

Enterprise feature — ข้อมูลมาจาก worker metrics aggregation

---

## 10. i18n

Prefix `CAMERA_HEALTH.*`

---

## 11. Responsive

KPI 1→3 cols; table horizontal scroll บนมือถือ

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `cameras-health.png` | ~1184×814 (#main-content) | health cards + ping status |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Nav list/health | ☑ | |
| KPI + table | ☐ | ต้องมี metrics ใน seed |
| FPS highlight | ☑ | &lt;10 red |

---

## 14. Known gaps / backlog

- ไม่มี drill-down ไป camera detail
- ไม่มี refresh manual — โหลดครั้งเดียว onInit
