# Video Wall — `live-wall`

**อัปเดต:** 2026-08-09  
**Product Hub:** [`live-wall`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/live-wall.png`  
**Route หลัก:** `/app/command-center/wall` · **Legacy:** `/app/live/wall` → redirect · **Priority:** **P2**

> **2026-08:** Video Wall เป็น workspace ของ [Command Center](./command-center.md) (แท็บ Map \| Wall)

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `live-wall` |
| **Role** | `tenant` |
| **Layout shell** | Command Center shell (`command-center.component`) + child route `wall` |
| **Component หลัก** | `frontend/apps/frontend/src/app/features/video-wall/video-wall.component.ts` |
| **Player ต่อช่อง** | `wall-slot-player.component.ts` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

NOC หลายช่อง — ดู pipeline พร้อมกัน 1×1 / 2×2 / 3×3 + feed เหตุการณ์ด้านข้าง

**PPE:** ติดตั้งหลายจุด PPE บน wall 2×2; highlight event จาก slot ที่ active

**ต่างจาก [live-overview](./live-overview.md) quick wall:** layout เต็ม, state แยก (`ivap_video_wall_state`), sidebar events ของเพจ (global detection toast ถูกข้ามบน `/command-center/wall`)

---

## 3. โครงสร้าง UI

```
CommandCenterComponent (shell: Map | Wall tabs)
└── router-outlet → VideoWallComponent
    ├── toolbar: app-view-toggle layout (1x1 | 2x2 | 3x3)
    ├── grid slots (1/4/9):
    │   mat-select pipeline per slot
    │   app-wall-slot-player (@defer viewport)
    └── aside xl:w-80:
        event filter: wall slots only | all
        cdk-virtual-scroll event list (max 50)
        clear, link → /app/events
```

| Layout | ช่อง |
|--------|------|
| 1×1 | 1 |
| 2×2 | 4 (default) |
| 3×3 | 9 |

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Layout toggle | 1×1/2×2/3×3 | resize slots; save localStorage |
| Slot select | pipeline running | WS/WebRTC stream ในช่อง |
| Event row click | คลิก | `/app/live/{pipelineId}` |
| Detail icon | คลิก | `EventDetailDialogComponent` |
| Event filter | wall / all | WS filter logic |
| Clear events | ปุ่ม | ล้าง list |
| Stream timeout | player | toast `VIDEO_WALL.STREAM_TIMEOUT` |

**Persistence:** `localStorage` key `ivap_video_wall_state` `{ layout, slots }` — migrate จาก `ivap_video_wall_slots` legacy

---

## 5. User flows

### Happy path

1. Command Center → แท็บ Wall (หรือ Live rail → Video Wall)
2. Layout 2×2 — เลือก 2 pipeline PPE running
3. ดู 4 ช่องพร้อมกัน; event จาก slot ไฮไลต์ ~2.6s
4. คลิก event → live stream เดี่ยว

### Edge cases

| กรณี | พฤติกรรม |
|------|----------|
| Pipeline stopped | option disabled |
| Filter wall + ไม่มี slot | `VIDEO_WALL.EMPTY_WALL` |
| Pipeline ถูกลบ | slot ว่างหลัง reload list |
| Browser camera | hidden ingest ใน slot player |

---

## 6. ฟอร์ม / Validation

mat-select per slot — ไม่มี submit

---

## 7. API / Services

| การกระทำ | ช่องทาง | Service |
|----------|---------|---------|
| Pipelines | GET `/pipelines` | `PipelineService.list` |
| Per-slot stream | WS / WHEP | `WallSlotPlayerComponent` |
| Live events | WS `/events` | `WebSocketService.connectEvents` |
| Detection alert (no floating toast) | pending events | `DetectionAlertService` ข้าม toast บน CC wall — เล่นเสียง + เติม sidebar events |

---

## 8. Guards / Redirects

Route หลักอยู่ใต้ `/app/command-center/wall` (CC shell แท็บ Map \| Wall). Legacy `/app/live/wall` redirect มาที่นี่ — Live rail ยังลิงก์ตรงไป CC wall

---

## 9. Feature flags

WebRTC ต่อ slot ผ่าน `SystemFeaturesService.mediamtxPublish()`  
Bbox overlay ต่อ pipeline + `client_bbox_overlay`

---

## 10. i18n

Prefix `VIDEO_WALL.*`, `PIPELINES.RUNNING/STOPPED`

---

## 11. Responsive

Grid 1 col mobile → md 2 col → lg 3 col (3×3); aside ด้านล่าง max-height บน mobile; `@defer` ลด initial load

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `live-wall.png` | ~1184×814 (#main-content) | แนะนำ layout 2×2 + อย่างน้อย 1 slot มี stream |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Layout persist | ☑ | localStorage |
| 1×1 / 3×3 | ☑ | |
| Event highlight on slot | ☑ | |
| Virtual scroll 50 events | ☑ | |
| Link events page | ☑ | |

---

## 14. Known gaps / backlog

- State แยกจาก live-overview quick wall (`ivap_live_hub_quick_wall_slots`)
- ไม่มี preset layout บันทึกเป็นชื่อ
- 3×3 บน mobile อ่านยาก — แนะนำ desktop NOC
