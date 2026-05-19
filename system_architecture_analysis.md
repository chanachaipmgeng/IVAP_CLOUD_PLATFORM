# AI Vision Platform — System Architecture Analysis

> **รีวิวล่าสุด:** 2026-04-20 (เทียบกับโค้ดในรีโป)  
> **รอบก่อน:** 2026-04-20 (ฉบับเดิม) — หัวข้อ critical หลายข้อ **แก้แล้ว** ดูตารางด้านล่าง

---

## ภาพรวมสถาปัตยกรรม

```
┌──────────────────────────────────────────────────────────────────┐
│                   FRONTEND (Angular 21+, standalone)               │
│  Dashboard · Playback · Video Wall · Pipelines · Events ·        │
│  Live · Analytics · AI Studio · Cameras · Users · Face · Settings│
├──────────────────────────────────────────────────────────────────┤
│              HTTP REST  +  WebSocket (`/api/v1/ws/...`)          │
├──────────────────────────────────────────────────────────────────┤
│                    BACKEND (FastAPI + Python)                    │
│  API v1: cameras · pipelines · events · dashboard · auth ·       │
│  websockets · ai_studio · users · settings · superadmin · …      │
├──────────────────────────────────────────────────────────────────┤
│  PostgreSQL  +  Redis (queue, cache, pub/sub, WS bridge)         │
├──────────────────────────────────────────────────────────────────┤
│        AI Worker (GPU/CPU) — inference + training queue          │
└──────────────────────────────────────────────────────────────────┘
```

---

## สรุปเทียบฉบับเดิม → โค้ดปัจจุบัน (2026-04-20)

| หัวข้อ (เอกสารเดิม) | สถานะ |
|---------------------|--------|
| ไม่มี `DELETE /pipelines/{id}` / ลบแบบ soft | **แก้แล้ว** — `DELETE` ใน `pipelines.py`; UI เรียก `pipelineService.delete()` + `ConfirmDialog`; เตือนเมื่อ **running** |
| WS `/events` accept ก่อนเช็ค Redis | **แก้แล้ว** — `websockets.py` `stream_events`: เช็ค `redis_client` **ก่อน** `await websocket.accept()` |
| `cameraProgressPct` ใช้ `cameras().length` ผิด | **แก้แล้ว** — ใช้ `totalCameras` signal เป็นตัวหาร (เทียบ `cameraCount` / กล้องทั้งหมด) |
| Video wall แค่ 4 ช่อง ไม่มี layout | **แก้แล้ว** — 1×1 / 2×2 / 3×3 + `localStorage` |
| `deletePipeline` ไม่เตือน running | **แก้แล้ว** — ข้อความยืนยันต่างกันเมื่อ `status === 'running'` |
| Pipeline scheduler UI | **มีแล้ว** — Pipeline dialog ขั้น 3 (schedule + alerts); **`event_label_mode` / `event_labels`** (PPE) ใน `ai_config` |
| Notification “ไม่มี UI” | **ไม่ตรง** — มี **Settings → Notifications** + ช่องทางหลายแบบ (รายละเอียดดู `settings` API) |
| Video wall multi-layout | **มีแล้ว** — ดูแถว Video wall ด้านบน |

**ยังเปิด / ต้องติดตาม:** performance **recordings** (รวมรายการใน memory ก่อน paginate), **pagination** `list_cameras` / `list_pipelines`, **pipeline list ไม่ realtime** จาก WS, **event consumer** ไม่มี DLQ, **WS retry** ไม่จำกัดครั้ง, **playback** keyboard / bulk events ฯลฯ

---

## จุดแข็ง (ยังใช้ได้)

| ด้าน | หมายเหตุ |
|------|----------|
| Frontend | Signals, lazy routes, `ChartThemeService`, media player รวมสตรีม |
| WebSocket | Events สายเดียว + กรอง `pipeline_id` ฝั่ง client |
| Dashboard | Poll 60s + aggregates แคช Redis; WS toasts สำหรับ detection |
| Worker | Multi-model cascade, ROI, schedule, event label filter (PPE), health heartbeat |
| Security | JWT, rate limit, WS auth |
| Ops | Prometheus, health endpoints, structured logging |

---

## ปัญหาที่ยังเปิด (backend / scale / UX)

### B1. Pipeline list ไม่ sync สถานะแบบ realtime
- โหลดตอนเข้าหน้า + หลัง action; ไม่ subscribe `PIPELINE_*` เพื่อรีเฟรชตารางอัตโนมัติ

### B2. Playback / `get_camera_recordings`
- รวมไฟล์ + event แล้ว sort; pagination ตัด **หลัง** รวมใน memory — โหลดสูงเมื่อไฟล์เยอะ
- พิจารณา: cache สั้น ๆ, จำกัดโฟลเดอร์วัน, หรือ index metadata

### B3. `list_cameras` / `list_pipelines` ไม่มี pagination
- tenant ใหญ่: response ใหญ่ในครั้งเดียว

### B4. Event consumer — ไม่มี DLQ / retry ชัด
- ถ้า DB error ระหว่างบันทึก event ควรมีมาตรการ retry หรือ dead-letter

### B5. WebSocket client retry ไม่จำกัดครั้ง
- `websocket.service.ts` — exponential backoff แต่ไม่หยุด; พิจารณา `MAX_RETRIES` หรือ reset เมื่อ user reconnect

### B6. Playback UX
- Keyboard shortcuts / auto-next clip — ตามแผน product (ดู `gap_analysis`)

---

## ฟีเจอร์แบ็กล็อก (อัปเดต)

| ID | รายการ | สถานะ |
|----|--------|--------|
| F1 | Playback heatmap / ปฏิทิน | ดู `gap_analysis` — อาจมีบางส่วน |
| F2 | Thumbnail บน scrubber | เปิด |
| F3 | Dashboard pending real-time ล้วนๆ จาก WS | มี poll + WS toast — ไม่ใช่ widget แยก |
| F4 | Pipeline schedule + event labels | **มี** — dialog + worker |
| F5 | Camera online/offline บนการ์ด | ดู `camera-list` — อาจมี indicator แล้ว |
| F6 | Events bulk handled | เปิด |
| F7 | Analytics export | `ExportService` — ตรวจ integration หน้า Analytics |
| F8 | Notification UI | **มี** Settings — ขยายตามช่องทางที่ต้องการ |
| F9 | Video wall layout | **มี** 1×1 / 2×2 / 3×3 |
| F10 | Playback clip ถัดไปอัตโนมัติ | เปิด / บางส่วน |

---

## ลำดับความสำคัญ (แนะนำ)

| ลำดับ | หัวข้อ | ประเภท |
|-------|--------|--------|
| 1 | Pagination `list_cameras` / `list_pipelines` | Scale |
| 2 | Recordings: ลดงานใน memory / cache | Performance |
| 3 | Pipeline list: WS หรือ poll สถานะ | UX |
| 4 | Event consumer: DLQ / retry | Reliability |
| 5 | WS retry cap | Stability |
| 6 | Events bulk, playback shortcuts | Feature |

---

## แผนเชิงเฟส (ย่อ)

1. **Performance:** pagination list APIs; ปรับ path recordings หรือ cache  
2. **Realtime:** pipeline table จาก events / interval สั้น  
3. **Reliability:** DLQ, WS max retry  
4. **Feature:** bulk events, playback UX

---

## API สรุป (อัปเดต 2026-04-20)

| Method | Path | Notes |
|--------|------|-------|
| GET | `/api/v1/cameras` | ยังไม่มี pagination (tenant ใหญ่ควรเพิ่ม) |
| GET | `/api/v1/cameras/{id}/recordings` | ⚠️ รวมรายการแล้ว paginate ใน memory |
| GET | `/api/v1/pipelines` | ยังไม่มี pagination |
| DELETE | `/api/v1/pipelines/{id}` | **มี** — 204 |
| POST | `/api/v1/pipelines/{id}/start` | ✅ |
| POST | `/api/v1/pipelines/{id}/stop` | ✅ |
| GET | `/api/v1/dashboard/aggregates` | ✅ แคช Redis |
| GET | `/api/v1/events` | ✅ + `q` |
| WS | `/api/v1/ws/events` | ✅ เช็ค Redis ก่อน accept |
| WS | `/api/v1/ws/stream/{pipeline_id}` | ✅ |

---

*เอกสารนี้แทนฉบับวิเคราะห์เดิมที่ระบุปัญหาซ้ำกับของที่แก้แล้ว — ใช้ตาราง “สรุปเทียบ” เป็นแหล่งความจริงเดียว*
