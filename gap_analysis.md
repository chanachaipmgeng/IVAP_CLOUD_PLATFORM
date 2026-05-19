# AI Vision Platform — Gap Analysis & Improvement Roadmap

> วิเคราะห์ ณ วันที่ 2026-05-06 | Docker build ✅ สำเร็จ  
> **Sync กับโค้ด:** อัปเดตล่าสุด P0-P5 (Spatial Analytics, Enterprise Recording, WS Dedicated Channel, Model Rollback)
> **Backend tests:** รัน `cd backend; pytest tests` — ชุดปัจจุบัน **180+** tests

---

## สถานะปัจจุบัน (✅ เสร็จแล้ว — สรุป)

| Phase | รายการสำคัญ |
|-------|-------------|
| Phase 1 | Pipeline DELETE, WebSocket race-fix, Dashboard calculation |
| Phase 2 | Pagination, Redis Cache, WS max retry |
| Phase 3 | Real-time pipeline status, Playback keyboard shortcuts + auto-play |
| Phase 4 | Events Bulk Actions, Camera TCP Ping / Online Status |
| UI / Ops | Video wall **layout 1×1 / 2×2 / 3×3** + `localStorage`; ช่อง **`WallSlotPlayerComponent`** — สตรีม WS เหมือน Live + กล้อง browser ฝัง **`inline-browser-webcam-push`** (`chromeless` + canvas encode ซ่อน) ไม่ต้องไป `/cameras/ingest/` |
| UI / Ops | Dashboard — toastr + เสียง + bell toggle บน WS detection; Events — live / แบนเนอร์; Notification **`POST /settings/test-notification`** + ปุ่มใน Settings |
| UI / Ops | Pipeline list — **`GET /pipelines/{id}/health`** + badge; worker **per-pipeline Redis heartbeat** (async task ~25s, TTL ~90s) |
| UI / Ops | AI model — **`GET /ai-models/{id}/stats`** + แผงใน model detail; Playback — **heatmap scrubber**; Analytics — export PNG / E-map / confidence / responsive |
| UI / Ops | Superadmin — **company usage** dialog; Face enroll — ขอบเขต user vs person libraryใน copy |
| Cameras | มุมมองการ์ด: **http/https** เล่นใน `<video>` พร้อมกันทุกใบ (`isDirectHttpPlayableStream`); **HLS `.m3u8`** ผ่าน **`hls.js`** ใน **`Html5VideoSurfaceComponent`** (`hlsMode` auto/force/off, ส่งต่อจาก **`MediaPlayerComponent`** `html5HlsMode`); RTSP บนการ์ด — แตะเปิดพรีวิว worker + ปุ่มหยุด |
| AI / Seed | **Seed** — สร้าง `AIModel` สำหรับ **ทุกไฟล์น้ำหนัก** ใน `models/` ที่ catalog ยังไม่รวม (label อัตโนมัติ); แถวที่ชี้ไฟล์หาย = **ไม่แสดง** ใน `GET /ai-models` + `GET /superadmin/models` ผ่าน `model_files.is_ai_model_visible_in_ui` |
| Superadmin | **POST** `/api/v1/superadmin/models` — `company_id` ไม่ส่ง/ว่าง = สร้าง **หลายแถว (ทุก company)**; แปลง `/models/…` → `/app/models_store/…`; ตอบ **201 + array**; หน้า **Global models** เลือก *All companies* หรือ company เดียว |
| Worker / UI | สตรีม + Playground: **`draw_bounding_boxes`** (`worker/utils.py`) — ตัวหนังสือบนเฟรม**สเกลกับขนาดเฟรม** (ไม่ใช้ 0.6 คงที่), **เส้นขอบดำ + ตัวอักษรขาว**, ป้าย**เหนือหรือใต้**กรอบกันตัดขอบ; ใช้กับ live + snapshot/Playground ที่ worker วาดทับ |
| Pipelines / Worker | **หลายคลาส (PPE):** `ai_config.event_label_mode` = `any` / `include` / `exclude` + `event_labels` — กรอง**เฉพาะ** detection แบบวัตถุ (non-`face*`) ก่อน `should_trigger_event`; ใบหน้าใช้ `face_alert_mode` — UI แก้ไขที่ Pipeline **ขั้น 3 Alerts** |

---

## สรุปการปรับปรุงเชิงลึก P0-P5 (Enterprise Grade) ✅

| Phase | รายละเอียดการปรับปรุงที่เสร็จสิ้น |
|-------|-----------------------------------|
| **P0 Quick Fixes** | แก้ไข WebSocket double update (UI ไม่กระพริบ), แก้บั๊ก Stacked Area Chart สัดส่วนผิด, นำ `source=all` ออกบังคับใช้ `db` สำหรับ Recording |
| **P1 Model Versioning** | เพิ่ม API `POST /ai-models/{id}/rollback`, เก็บ version metadata (label, size, author), เพิ่ม UI History Panel + ปุ่ม Rollback |
| **P2 Pipeline WS** | แยกช่อง Redis `ai_vision:pipeline_status` ออกจาก events, เพิ่มระบบแจ้งเตือน `PIPELINE_HEALTH_DEGRADED` หาก worker ค้าง |
| **P3 Enterprise Recording** | เปลี่ยนระบบ Playback ไปใช้ตาราง `video_recordings` แทนสแกนดิสก์ (SQL LIMIT/OFFSET), ลบ UI เลือก Data Source |
| **P4 Advanced Analytics** | เพิ่มกราฟ Top-N Cameras, ตาราง Top Pipelines, และการกระจาย Event แบบรายชั่วโมง (Peak Hours) ผ่าน `/dashboard/aggregates` |
| **P5 Spatial Analytics** | เพิ่ม Spatial Heatmap (ดึง Bounding Box มาวางบนกริด 20x20) และระบบประเมิน Dwell Time Analysis แยกตามกล้อง |

---

## ช่องว่างที่ควรเพิ่มเติมในอนาคต (Next Steps)

### Medium Priority
- **Camera Map / E-Map** — drag จุดกล้องบนแผนที่ (วันนี้ตำแหน่งผ่านฟอร์มกล้อง)
- **Cameras** — optional UI “บังคับ HLS” (`html5HlsMode='force'`) เมื่อ URL ไม่ลงท้าย `.m3u8`
- **Clip Lifecycle** — Background service ลบคลิปวิดีโอและ Event อัตโนมัติเมื่ออายุเกิน (Data Retention Policy)

### Low Priority
- **Face** — Person Library แยกจาก user enroll (entity + สิทธิ์)
- **Audit** — Tenant activity ใน Settings
- **Mobile** — จูน responsive เพิ่มตามอุปกรณ์จริง
