# Live — ศูนย์ดูสด — `live-overview`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`live-overview`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/live-overview.png`  
**Route:** `/app/live/overview` (default `/app/live` → redirect overview)  
**Priority:** **P0** (hub Live monitor — คู่กับ [live-stream.md](./live-stream.md))

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `live-overview` |
| **Role** | `tenant` |
| **Layout shell** | `LiveLayoutComponent` + `LiveNavComponent` (section rail: overview / wall / playback) |
| **Component หลัก** | `frontend/apps/frontend/src/app/features/live-hub/live-hub.component.ts` |
| **Selector** | `app-live-hub` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

Hub ดูสด — เห็น pipeline แยกตามกล้อง, feed เหตุการณ์ล่าสุด, quick wall 2×2, แผนที่ floor plan (ถ้ามี)

**PPE:** ทางลัดเปิด live stream ของ pipeline ที่ running; ติดตาม event realtime ขณะทดสอบ site

**ต่างจาก [live-stream](./live-stream.md):** หน้านี้เป็นศูนย์รวม — stream เดี่ยวอยู่ที่ `/app/live/:pipelineId`

---

## 3. โครงสร้าง UI

```
LiveLayoutComponent
├── LiveNavComponent (overview | wall | playback)
└── LiveHubComponent
    ├── shortcut cards → /live/wall, /pipelines
    ├── section: Pipelines by camera (grouped list + Open Live)
    ├── section: Live events feed (WS + initial REST)
    ├── section: Quick wall 2×2 (WallSlotPlayerComponent × 4)
    └── section: Map (location floor plan + camera dots)
```

| Section | รายละเอียด |
|---------|------------|
| Pipelines by camera | `cameraPipelineGroups` — ปุ่ม Live เฉพาะ `status === 'running'` |
| Events feed | สูงสุด 40 rows; WS append; REST bootstrap 25 |
| Quick wall | `localStorage` key `ivap_live_hub_quick_wall_slots` |
| Map | ต้องมี `map_image_url` + `map_pos_x/y` บนกล้อง |

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Open Live | คลิก (pipeline running) | `/app/live/{id}` |
| Card Video Wall | คลิก | `/app/live/wall` |
| Card Pipelines | คลิก | `/app/pipelines` |
| Quick wall slot | mat-select pipeline | WS player ในช่อง; เก็บ localStorage |
| Map dot | คลิกกล้อง | running → live stream; else camera preview dialog |
| Location select | dropdown | สลับ floor plan |

---

## 5. User flows

### PPE happy path

1. Sidebar **Live monitor** → overview (default)
2. ดูรายการ pipeline ตามกล้อง — สถานะ running/stopped
3. กด **Open Live** บน pipeline PPE ที่ running
4. ดู events feed อัปเดตเมื่อ worker ส่ง detection
5. (Optional) ตั้ง quick wall 2 ช่องสำหรับ 2 จุด PPE

### Edge cases

| กรณี | พฤติกรรม |
|------|----------|
| ไม่มี pipeline | `LIVE_HUB.NO_PIPELINES` |
| Pipeline stopped | ปุ่ม Live disabled |
| ไม่มี floor plan | `LIVE_HUB.NO_MAP` |
| Stream timeout ใน quick wall | toast `VIDEO_WALL.STREAM_TIMEOUT` |
| Superadmin | `?company_id=` ใน query |

---

## 6. ฟอร์ม / Validation

mat-select เท่านั้น (location, quick wall slots) — ไม่มี submit form

---

## 7. API / Services

| การกระทำ | Endpoint | Service |
|----------|----------|---------|
| Bootstrap | forkJoin pipelines + cameras + locations | `PipelineService`, `CameraService`, `LocationService` |
| Recent events | GET `/events?limit=25` | `EventService.list` |
| Live events | WS `/events` | `WebSocketService.connectEvents` |
| Quick wall stream | WS per slot | `WallSlotPlayerComponent` |
| Floor plan image | static URL | `environment.staticUrl` + `map_image_url` |

---

## 8. Guards / Redirects

| Route | พฤติกรรม |
|-------|----------|
| `/app/live` | redirect `overview` |
| `/app/live/:pipelineId` | ซ่อน hub header (`hideHubHeader`) — ดู live-stream spec |

Nav URL pipeline stream → sidebar ไฮไลต์ **Pipelines** (ไม่ใช่ Live)

---

## 9. Feature flags

Quick wall ใช้ pipeline running — ไม่มี flag แยก  
WebRTC ใน quick wall ผ่าน `WallSlotPlayerComponent` (เหมือน video wall)

---

## 10. i18n

Prefix `LIVE_HUB.*`, `VIDEO_WALL.SLOT`, `PIPELINES.RUNNING/STOPPED`

---

## 11. Responsive

2-col grid overview → 1 col mobile; pipeline «Open Live» แสดงบน mobile (opacity 100); quick wall 1 col → 2 col sm; map responsive max-width 960px

---

## 12. Screenshots

`live-overview.png` — ควรมี pipeline groups + events (seed)

---

## 13. Audit checklist (P0)

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Default `/app/live` → overview | ☑ | |
| Open Live → stream | ☑ | |
| WS events ใน feed | ☑ | |
| Quick wall บันทึก slot | ☑ | localStorage |
| ลิงก์ wall / pipelines | ☑ | |
| Map (ถ้ามี emap data) | ☐ | P2 optional |

---

## 14. Known gaps / backlog

- Map ต้อง setup E-Map ก่อน — [locations.md](./locations.md) + emap Product Hub
- Quick wall แยก storage จาก full video wall (`/app/live/wall`)
- ไม่มี deep-link ไป overview จาก pipeline list (ใช้ live โดยตรง)
