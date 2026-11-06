# สตรีมวิดีโอ / WebSocket เทียบกับ HTTP ทุกเฟรม (IVAP)

เอกสารนี้สรุปทางเลือกสำหรับส่งภาพจากเบราว์เซอร์หรืออุปกรณ์ไป backend เพื่อประมวลผลควัน/ไฟหรือ analytics อื่น — และว่าตรงกับโค้ด IVAP ปัจจุบันอย่างไร

---

## สรุปเปรียบเทียบ

| แนวทาง | ข้อดี | ข้อควรระวัง | เหมาะเมื่อ |
|--------|--------|----------------|-------------|
| **HTTP POST ทุกเฟรม** (เช่น `POST /ai-models/hazards/detect`) | ใช้ของที่มีแล้ว, ง่ายต่อ debug, รองรับ auth/middleware เดิม | Overhead header ต่อคำขอ, ต้องจัดการ rate limit / คิวเอง | โหมดทดสอบ, ความถี่ต่ำ–กลาง |
| **WebSocket ส่งเฟรม (uplink)** | คอนเนกชันเดียว, ลด TLS handshake ซ้ำ, จัดคิวฝั่งเซิร์ฟเวอร์ได้ชัด | ต้องออกแบบโปรโตคอล (ขนาดข้อความ, binary vs base64), auth บน WS, ป้องกัน message ใหญ่เกิน | ต้องการ real-time จากเบราว์เซอร์หลายจุด |
| **ส่งเป็นชุด (batch) บน WS หรือ HTTP** | ลดจำนวน round-trip, inference ทีละ “ช่วงเวลา” | Latency สูงขึ้นเล็กน้อย, ต้องกำหนดขนาดชุด/timeout | โหลดเซิร์ฟเวอร์สูง, ต้องการ throughput |
| **สตรีมวิดีโอจริง (WebRTC / RTSP / HLS + worker)** | สเกลแบบผู้ให้บริการวิดีโอ, decode ฝั่งเซิร์ฟเวอร์ | ซับซ้อนมาก, ต้อง pipeline แยกจาก REST | กล้อง IP, NVR, ศูนย์ปฏิบัติการ |

**สำคัญ:** การเปลี่ยนจาก HTTP เป็น WebSocket **ไม่ได้ลดงาน inference** — ยังต้องรันโมเดลต่อ “หน่วยเวลา” หรือต่อ “เฟรมที่เลือก” อยู่ดี สิ่งที่ลดได้คือ overhead ของโปรโตคอลและการจัดการคอนเนกชัน

---

## สถานะใน IVAP ปัจจุบัน

### WebSocket ที่มีอยู่ (`IVAP_SERVICE`)

- เส้นทาง: `GET /video-analytics/ws/{company_id}` (ผ่าน gateway ตามที่ frontend ต่อ)
- **ทิศทางหลัก: server → client** — แจ้ง `video_frame`, `alert`, `camera_status` ไปยัง client ที่ subscribe
- ข้อความจาก client ที่รองรับแล้ว (ใน `websocket_manager.handle_message`):
  - `subscribe_camera` / `unsubscribe_camera`
  - `ping` → `pong`
  - **`hazard_frame`** — อัปโหลดเฟรม (base64) ให้รัน `detect_environmental_hazards` ฝั่งเซิร์ฟเวอร์ แล้วตอบ `hazard_detection_result` / `hazard_frame_throttled` / `hazard_frame_error` (ดู `ws_hazard_ingest.py`, ตั้งค่า `WS_HAZARD_*` ใน settings)
  - **การเชื่อมต่อ:** แนะนำ `GET .../ws/{company_id}?token=<JWT>` — ตรวจใน `auth/websocket_auth.py` (`WS_REQUIRE_JWT`, เปรียบเทียบ `company_id` ใน token กับ path; super_admin / admin_system ยกเว้น mismatch ได้)

### ประมวลผลวิดีโอแบบสตรีม (ฝั่งเซิร์ฟเวอร์)

- `video_processing_service` / pipeline กล้อง (เช่น RTSP) เป็นทางที่ใกล้เคียง “สตรีมแล้วประมวลผลเป็นชุด” — ทำงานบน worker ไม่ใช่ส่งทุกเฟรมจาก SPA ทาง HTTP

### หน้า Smoke / Fire ทดสอบ (Angular)

- ใช้ **HTTP** ไป `POST .../ai-models/hazards/detect` (และโมเดลอื่นตามปุ่ม) — เหมาะกับ dev / โหลดต่ำ

---

## ทางเลือกออกแบบ (ถ้าจะพัฒนาต่อ)

### 1) WebSocket uplink + ประมวลผลตามช่วงเวลา (แนะนำเป็นขั้นกลาง)

**แนวคิด**

- Client เปิด WS เดียว (อาจใช้คนละ path กับ broadcast เพื่อแยกบทบาท หรือใช้ path เดียวกันแต่แยก `type`)
- ส่งข้อความ เช่น `browser_frame` พร้อม `camera_id`, `image_base64` หรือ **binary frame** (ต้องเปลี่ยน `receive_text` เป็นรองรับ `receive_bytes` ด้วย)
- **ฝั่งเซิร์ฟเวอร์:** ไม่ต้องรันโมเดลทุกข้อความ — เก็บใน buffer แล้วรันทุก N ms หรือทุก K เฟรม (สเกจูลเลอร์ต่อ `camera_id`)

**ข้อที่ต้องออกแบบ**

- ขนาดสูงสุดต่อข้อความ / ต่อวินาที (กัน DoS)
- Auth: ตรวจ JWT/query ตอน upgrade WS (หรือข้อความแรก `auth`)
- คิวงาน inference แบบ **worker เดียวต่อ GPU** หรือ semaphore

### 2) HTTP แบบ batch

- `POST` body: `{ "frames": [ "data:image/jpeg;base64,...", ... ], "camera_id": "..." }`
- Backend รับแล้วเลือกเฟรมกลางหรือเฟรมสุดท้ายไปรันครั้งเดียว หรือรันหลายเฟรมแล้วรวมผล

เหมาะถ้ายังไม่อยากแตะ WebSocket — แต่แต่ละ batch ยังเป็น HTTP request ใหญ่

### 3) สตรีมวิดีโอจริง (ระยะยาว)

- **WebRTC:** เบราว์เซอร์ส่งไป media server → แปลงเป็นรูปแบบที่ worker อ่านได้
- **RTSP / ONVIF:** กล้องส่งตรงเข้า IVAP / media gateway (โครงสร้างใกล้ production monitoring)

ชั้นนี้แยกจากหน้า “ทดสอบจากกล้องในเครื่อง” ใน portal

---

## แผนดำเนินการแบบเป็นขั้น (ภายใน repo นี้)

1. **ระยะสั้น:** คง HTTP + ปรับช่วงยิง/resize ภาพฝั่ง client (ทำบางส่วนในหน้า smoke-fire แล้ว)
2. **ระยะกลาง:** เพิ่ม WS message type + handler ใน `WebSocketManager` ที่ enqueue เฟรมแล้วเรียก `detect_environmental_hazards` ตามช่วงเวลา
3. **ระยะยาว:** รวมกับ pipeline กล้อง RTSP ที่มี — ไม่ซ้ำซ้อนส่งเฟรมจาก browser ถ้ามีแหล่งสตรีมเดียวกันแล้ว

---

## อ้างอิงไฟล์ในโปรเจกต์

| ส่วน | ไฟล์ |
|------|------|
| WS เข้า/ออก, subscribe กล้อง | `IVAP_SERVICE/src/services/websocket_manager.py` |
| Route WS | `IVAP_SERVICE/src/routes/video_analytics_routes.py` |
| Schema ข้อความ WS | `IVAP_SERVICE/src/schemas/video_analytics_schema.py` (`VideoFrameMessage` ฯลฯ) |
| Inference ควัน/ไฟ | `IVAP_SERVICE/src/routes/ai_models_routes.py`, `IVAP_SERVICE/src/services/ai_models_service.py` |
| Client WS | `IVAP_WEB/src/app/core/services/websocket.service.ts` |

---

## สรุปคำตอบสั้นๆ

- **“สตรีมไป backend แล้วประมวลผลเป็นชุด”** = ฝั่งเซิร์ฟเวอร์รับสตรีมหรือเฟรมหลายๆ อัน แล้ว **สเกจูล inference** (ไม่ทุกเฟรม) — ใน IVAP ใกล้ที่สุดคือ pipeline วิดีโอ/กล้องที่มีอยู่ หรือออกแบบ buffer + worker ใหม่สำหรับเฟรมจาก browser  
- **“WebSocket แทน HTTP ทุกเฟรม”** = ลดค่าใช้จ่ายของการเปิดคำขอซ้ำ แต่ต้อง **นิยามโปรโตคอล + auth + จำกัดขนาด/ความถี่** และยังต้อง **batch หรือ throttle การรันโมเดล** อยู่ดี

ถ้าต้องการให้ลงมือ implement ขั้น “WS uplink + queue + เรียก hazards ทุก N ms” ใน repo นี้ ให้ระบุว่าต้องการใช้ path WS เดิม (`/video-analytics/ws/...`) หรือแยก endpoint ใหม่เพื่อไม่ปะปนกับ broadcast
