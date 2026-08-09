# Command Center (`/app/command-center`)

แผนที่รวมศูนย์ (Leaflet) สำหรับเฝ้าระวังและตอบสนองเหตุ — ใช้ข้อมูลจริงจาก backend ทั้งหมด (ไม่มี demo layer)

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
2. **Incident (Zero-Click Response)** — auto-escalate เมื่อ event `severity=critical`; flyTo กล้อง; popup วิดีโอสด + ปุ่ม **Handle / Dismiss** (`PUT /events/{id}/handle`) + **Fullscreen focus** วิดีโอจริง

## Features (ทั้งหมดเป็นของจริง)

- Camera markers พร้อม badge จำนวน pending events; hover = live video popup; click = เปิด `/app/live/{pipelineId}`
- Location markers (lat/lng จาก `locations`)
- Risk zones คำนวณ per-camera จาก event stats API (critical/warning/moderate)
- วางกล้องที่ยังไม่มีพิกัดบนแผนที่ (`PUT /cameras/{id}` latitude/longitude)
- จัดการ incident: handle/dismiss ผ่าน events API, ลิงก์ไปหน้า events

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
