# E-Map — `emap`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`emap`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/emap.png`  
**Route:** `/app/locations/:locationId/map` · **Priority:** **P2**

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `emap` |
| **Role** | `tenant` |
| **Component หลัก** | `emap-location.component.ts` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

วางตำแหน่งกล้องบน floor plan — ใช้ใน [live-overview](./live-overview.md) map section

**PPE:** optional — ช่วย operator หาจุดกล้องบนแผนชั้น

---

## 3. โครงสร้าง UI

```
header: title, location name, back → /app/locations
main canvas: floor plan img + camera markers (% pos)
sidebar (admin only): unassigned cameras — cdkDrag → drop on plan
WS highlight: marker pulse red เมื่อมี event จาก pipeline ของกล้อง
```

**Drag:** `company_admin` / `superadmin` เท่านั้น — pointer drag บน marker หรือ drop จาก sidebar

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Marker click | คลิก | `CameraPreviewDialogComponent` |
| Drag marker | pointer | PATCH camera `map_pos_x/y`, `location_id` |
| Drag from sidebar | cdkDrop | วางจุดบนแผน |
| Live event WS | auto | highlight 4s |

---

## 5. User flows

1. Locations → location มี `map_image_url` → เปิด E-Map
2. ลากกล้อง unassigned ลงแผน
3. ปรับตำแหน่ง marker → toast saved
4. คลิก marker → preview

---

## 6. ฟอร์ม / Validation

ไม่มีฟอร์ม — อัปโหลดแผนทำที่ [locations.md](./locations.md)

---

## 7. API / Services

| การกระทำ | Endpoint | Service |
|----------|----------|---------|
| Location | GET `/locations/{id}` | `LocationService.getById` |
| Cameras | GET `/cameras` | `CameraService.list` |
| Update position | PATCH `/cameras/{id}` | `CameraService.update` |
| Pipelines map | GET `/pipelines` | WS event → camera highlight |

---

## 8. Guards / Redirects

ไม่มี floor plan → ข้อความ `EMAP.NO_FLOOR_PLAN`

---

## 9. Feature flags

Drag ตาม role — user ทั่วไปดูอย่างเดียว

---

## 10. i18n

Prefix `EMAP.*`

---

## 11. Responsive

Canvas flex + sidebar 256px; mobile sidebar ด้านล่างหรือ stack

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `emap.png` | ~1184×814 (#main-content) | ต้องมี location + map image ใน seed |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Back locations | ☑ | |
| Admin drag save | ☐ | |
| WS highlight | ☐ | |
| Preview dialog | ☑ | |

---

## 14. Known gaps / backlog

- ไม่มี upload แผนบนหน้านี้ — ทำที่ locations
- ไม่เปิด live stream โดยตรง (preview dialog เท่านั้น) — ต่างจาก live-overview map click
