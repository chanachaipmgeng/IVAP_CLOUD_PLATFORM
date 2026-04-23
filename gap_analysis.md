# AI Vision Platform — Gap Analysis & Improvement Roadmap

> วิเคราะห์ ณ วันที่ 2026-04-20 | Docker build ✅ สำเร็จ  
> **Sync กับโค้ด:** อัปเดต 2026-04-23 (Analytics heatmap + `heatmap_timezone`; **`/app/ai-models`** + upload/versions; Playback **`source=db`**)  
> **Backend tests:** รัน `cd backend; pytest tests` — ชุดปัจจุบัน **180** tests (`pytest --collect-only`) รวม `test_model_files`, `test_ai_models_tenant`, recordings **`source`**, `event_label` filter, settings test-notification, pipeline health, AI model stats, superadmin (company usage + upload/versions), `GET /cameras` = `{items,total}`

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
| UI / Ops | Superadmin — **company usage** dialog; Face enroll — ขอบเขต user vs person library ใน copy |
| Cameras | มุมมองการ์ด: **http/https** เล่นใน `<video>` พร้อมกันทุกใบ (`isDirectHttpPlayableStream`); **HLS `.m3u8`** ผ่าน **`hls.js`** ใน **`Html5VideoSurfaceComponent`** (`hlsMode` auto/force/off, ส่งต่อจาก **`MediaPlayerComponent`** `html5HlsMode`); RTSP บนการ์ด — แตะเปิดพรีวิว worker + ปุ่มหยุด |
| AI / Seed | **Seed** — สร้าง `AIModel` สำหรับ **ทุกไฟล์น้ำหนัก** ใน `models/` ที่ catalog ยังไม่รวม (label อัตโนมัติ); แถวที่ชี้ไฟล์หาย = **ไม่แสดง** ใน `GET /ai-models` + `GET /superadmin/models` ผ่าน `model_files.is_ai_model_visible_in_ui` |
| Superadmin | **POST** `/api/v1/superadmin/models` — `company_id` ไม่ส่ง/ว่าง = สร้าง **หลายแถว (ทุก company)**; แปลง `/models/…` → `/app/models_store/…`; ตอบ **201 + array**; หน้า **Global models** เลือก *All companies* หรือ company เดียว |
| Worker / UI | สตรีม + Playground: **`draw_bounding_boxes`** (`worker/utils.py`) — ตัวหนังสือบนเฟรม**สเกลกับขนาดเฟรม** (ไม่ใช้ 0.6 คงที่), **เส้นขอบดำ + ตัวอักษรขาว**, ป้าย**เหนือหรือใต้**กรอบกันตัดขอบ; ใช้กับ live + snapshot/Playground ที่ worker วาดทับ |
| Pipelines / Worker | **หลายคลาส (PPE):** `ai_config.event_label_mode` = `any` / `include` / `exclude` + `event_labels` — กรอง**เฉพาะ** detection แบบวัตถุ (non-`face*`) ก่อน `should_trigger_event`; ใบหน้าใช้ `face_alert_mode` — UI แก้ไขที่ Pipeline **ขั้น 3 Alerts** |

---

## Sync กับโค้ดจริง (ลดความซ้ำซ้อนในแผน)

| หัวข้อใน gap เดิม | สถานะจริง |
|-------------------|-----------|
| **Video Wall Multi-layout (P0 #1)** | ✅ `layoutMode`, grid 1/4/9, localStorage |
| **Pipeline Scheduler UI (P0 #2)** | ✅ มีใน Pipeline Dialog + worker `is_within_schedule()` |
| **Notification Test (P0 #3)** | ✅ API + UI Settings |
| **Dashboard alerts (P1 #4)** | ✅ toastr + เสียง + toggle |
| **Pipeline per-health (P1 #5)** | ✅ Redis + GET health + badge |
| **Events live (P1 #6)** | ✅ WS + banner / prepend |
| **AI model stats (P1 #7)** | ✅ GET stats + UI |
| **Analytics date range / export PNG (P2 #10)** | ✅ Last 7/30/90 + custom + PNG export |
| **Audit Log UI (P3 #13)** | ✅ Superadmin → Audit Logs; tenant Settings = ขอบเขตใหม่ |
| **E-Map (P2 #8)** | ✅ + คลิก marker → พรีวิว — ยังขาด: drag จุดบนแผนที่ |
| **Confidence / Playback heatmap / Usage / Mobile polish** | ✅ ตามแถว “สถานะปัจจุบัน” |

---

## ช่องว่างที่ควรเพิ่มเติม (ยังทำหรือทำไม่ครบ)

### P1 — High Impact

- **Analytics** — chart type เพิ่ม (นอกจากชุดปัจจุบัน)

### P2 — Medium

- **Camera Map / E-Map** — drag จุดกล้องบนแผนที่ (วันนี้ตำแหน่งผ่านฟอร์มกล้อง)
- **Cameras** — optional UI “บังคับ HLS” (`html5HlsMode='force'`) เมื่อ URL ไม่ลงท้าย `.m3u8`

### P3 — Low

- **Face** — Person Library แยกจาก user enroll (entity + สิทธิ์)
- **Audit** — Tenant activity ใน Settings
- **Mobile** — จูน responsive เพิ่มตามอุปกรณ์จริง

---

## Priority Matrix (เหลือจริง)

```
Priority │ Effort   │ Feature
─────────┼──────────┼──────────────────────────────────────
P1       │ 1–2d     │ Analytics chart types เพิ่ม
P2       │ 2–4d     │ E-Map drag ตำแหน่งกล้อง
P2       │ 0.5d     │ Camera: ตัวเลือก force HLS บน UI (ถ้าต้องการ)
P3       │ …        │ Face library / Tenant audit / Mobile
```

---

## AI Model / Worker — ช่องว่างที่สำคัญ (ยาว)

| ช่องว่าง | ปัญหา | แนวทาง |
|---------|-------|--------|
| **Worker Crash Recovery** | crash ไม่ restart | Docker `restart: always` + health check |
| **Model Hot-Reload** | restart worker ทั้งหมด | Redis `model:reload:{pipeline_id}` |
| **Confidence Calibration** | tuning UI | Slider ใน Pipeline dialog (**มีแล้ว** — ปรับ UX เพิ่มได้) |
| **Batch Inference** | ทุก frame | `skip_frames` |
| **GPU Memory** | ไม่ monitor | `GET /worker/stats` |
| **Model Versioning** | ทับไฟล์เก่า | versioning + rollback |

---

## Quick Wins (ถัดไป)

1. E-Map drag ตำแหน่งกล้อง (ถ้าต้องการ UX แผนที่เต็มรูปแบบ)  
2. Analytics — chart type / preset เพิ่ม  
3. Force HLS toggle บนการ์ดกล้อง (กรณี URL ไม่มี `.m3u8`)
