# Command Center (`/app/command-center`)

แผนที่รวมศูนย์ (Leaflet) สำหรับเฝ้าระวังและตอบสนองเหตุ — ใช้ข้อมูลจริงจาก backend ทั้งหมด (ไม่มี demo layer)

> **2026-08:** ยุบหน้า Live overview (`/app/live/overview`) มารวมที่นี่ — route เดิม redirect มาหน้านี้ ดู [live-overview.md](./live-overview.md)

## Route & entry

| Item | Value |
|------|--------|
| Route | `/app/command-center` |
| Component | `features/command-center/command-center.component.ts` |
| Nav | Tenant sidebar → Pipelines & live → `NAV.COMMAND_CENTER` |
| Layout | Edge-to-edge via `ivap-section-page--stream` |

## Component map

| Piece | Path |
|-------|------|
| Page shell | `command-center.component.*` |
| Map | `components/cg-map/cg-map.component.*` |
| Store | `stores/command-center.store.ts` |
| Types | `models/command-center.models.ts` |

## Modes

1. **Normal (Proactive Vigilance)** — risk heatmap ต่อกล้องจาก `GET /events/stats/by-camera` (24 ชม.), แผง system health (กล้อง online, pipelines running/error, pending events), live alert feed + severity filter, camera grid (live thumbs)
2. **Incident (Zero-Click Response)** — auto-escalate เมื่อ event `severity=critical`; flyTo กล้อง; popup แสดง snapshot (ไม่เปิด WS ซ้ำ); ปุ่ม **Handle / Dismiss** (`PUT /events/{id}/handle`) + **Fullscreen focus** เป็นเจ้าของ live player

## Features (ทั้งหมดเป็นของจริง)

- Camera markers พร้อม badge จำนวน pending events; hover = **snapshot/placeholder** (ไม่เปิด live WS); click = เปิด `/app/live/{pipelineId}`
- Location markers (lat/lng จาก `locations`)
- Risk zones คำนวณ per-camera จาก event stats API (critical/warning/moderate)
- วางกล้องที่ยังไม่มีพิกัดบนแผนที่ (`PUT /cameras/{id}` latitude/longitude)
- จัดการ incident: handle/dismiss ผ่าน events API, ลิงก์ไปหน้า events

### รวมจาก Live overview เดิม (2026-08)

- **สลับมุมมองแผนที่ Geo / แผนผังอาคาร** — ปุ่ม toggle เหนือแผนที่ (แสดงเมื่อมี location ที่อัปโหลด `map_image_url`); แผนผังแสดงจุดกล้อง (`map_pos_x/y` เป็น %) — จุดเขียว = pipeline รันอยู่ (click → live), เทา = เปิด `CameraPreviewDialogComponent`; เข้าโหมด incident / วางพิกัดกล้อง จะบังคับกลับ geo view อัตโนมัติ
- **Event detail dialog** — ปุ่ม info บนแถว alert เปิด `EventDetailDialogComponent` (เก็บ `EventResponse` ดิบไว้ใน `CgLiveAlert.raw`; WS event ผ่าน `eventResponseFromWsRecord`)
- **การ์ดกล้องขวา** — เรียง running ก่อน; **live players สูงสุด 4** (`[pipeline]` ส่งให้ `app-wall-slot-player`); เติม preview นิ่งถึง 8; ข้าม pipeline ที่ focus overlay เปิดอยู่
- **ลิงก์ด่วน** — Events / Video wall / Playback / Pipelines ในแผง System health
- Route เดิม `/app/live/overview` → redirect มาหน้านี้; `/app/live` → redirect `wall`; command palette (`ctrl+l`) ชี้มาหน้านี้

### เสถียรภาพสตรีม (2026-08)

- ห้ามเปิด WebSocket สดซ้ำสำหรับ `pipelineId` เดียวกันใน hover + incident + focus + sidebar
- API ใช้ shared Redis pubsub fanout (`stream_fanout`) — อย่าสมมติ 1 pubsub ต่อ client

## APIs

- `GET /cameras`, `PUT /cameras/{id}` (`latitude`, `longitude`)
- `GET /locations`
- `GET /pipelines`
- `GET /events?start_date=<24h>&limit=100`
- `GET /events/stats/by-camera?hours=24` — per-camera severity buckets (**ใหม่** สำหรับหน้านี้)
- `GET /events/pending-count`
- `PUT /events/{event_id}/handle` — handled/dismissed
- `WS /ws/events`, `/ws/pipeline-status`, `/ws/stream/{pipelineId}`

## Backend schema

Migration `044_geo_coordinates` — nullable `latitude`/`longitude` on `cameras` and `locations`.
