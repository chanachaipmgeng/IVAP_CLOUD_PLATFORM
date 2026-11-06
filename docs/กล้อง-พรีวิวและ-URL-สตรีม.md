# กล้อง — พรีวิว (ไม่มี Pipeline) และการเลือก URL สตรีม

เอกสารนี้อธิบายโฟลว์ **พรีวิวกล้อง** ใน IVAP, สถานะบนหน้ารายการ, การแก้ URL และวิธีใส่ URL ให้ **Inference Worker** เปิดสตรีมได้จริง (รวมกรณีใช้ **MediaMTX** หรือ NVR อื่น)

---

## 1. โฟลว์ระบบ (มาตรฐานโปรเจ็กต์)

1. **Frontend** — เรียก `POST /api/v1/cameras/preview/start` (body: `stream_url`, `protocol`) → ได้ `preview_session_id`  
   - `company_admin`: ใช้บริษัทจาก JWT  
   - `superadmin`: ต้องส่ง query **`company_id`**  
   - **`protocol=browser`** — API ตอบ **400** (Worker/OpenCV ไม่รองรับ); ใช้หน้า **Ingest** + pipeline แทน
2. **API** — เขียน meta ลง Redis (`ai_vision:camera_preview_meta:{session_id}`) แล้ว enqueue งานไป **`ai_vision:task_queue`**
3. **Worker** — รับ `action: camera_preview_start` เปิดสตรีมด้วย OpenCV/PyAV แล้ว publish เฟรม JPEG ไป **`ai_vision:stream:preview:{session_id}`**
4. **API WebSocket** — `WS /api/v1/ws/camera-preview/{session_id}?token=<JWT>` subscribe Redis แล้วส่ง bytes ไปเบราว์เซอร์
5. **หยุด** — `POST /api/v1/cameras/preview/{session_id}/stop` → ลบ meta + enqueue `camera_preview_stop` → ตอบ **200** พร้อม `{ "stopped": true, "preview_session_id": "..." }`

**หมายเหตุ:** พรีวิวต้องมี **Worker รันอยู่** และ Worker ต้อง **เข้าถึง `stream_url` ได้จากเครือข่ายของมันเอง** (ไม่ใช่แค่เครื่องที่เปิดเว็บ)

**Pipeline vs พรีวิว:** เมื่อ Start pipeline ระบบส่ง `camera_stream_url` ไป worker **ครั้งเดียวตอน enqueue** — แก้ URL ใน DB แล้ว pipeline ที่ **running** ยังใช้ URL เก่าจนกว่าจะ Stop แล้ว Start ใหม่

---

## 2. หน้า UI (`/app/cameras`)

| ตำแหน่ง | พฤติกรรม |
|---------|----------|
| **มุมมองเริ่มต้น** | **ตาราง** (`localStorage` `camera_view_mode`) |
| **มุมมองการ์ด** | แสดง **`preview_image_url`** (snapshot ที่บันทึก) — **ไม่ฝัง live preview**; **คลิก thumbnail** หรือปุ่ม play → dialog พรีวิวสด; ถ้า offline/disabled → เบลอ snapshot + ไอคอน `videocam_off`; chip **ไปป์ไลน์** (จำนวน total/running) → `/app/pipelines?camera_id=`; ปุ่มหลัก Play + Edit; Ping / Pipelines / Delete ในเมนู ⋮ |
| **มุมมองตาราง** | ปุ่ม play + **account_tree** (Pipelines) + ping + edit + delete; แถวชื่อกล้องมี chip ไปป์ไลน์ |
| **ตัวกรอง** | ค้นหา, protocol, เปิด/ปิดใช้งาน (`is_active`), **connectivity** (ออนไลน์/ออฟไลน์ — client-side จาก ping ในหน้า) |
| **สถานะ (2 ชั้น)** | **เปิด/ปิดใช้งาน** (`is_active` — badge สีฟ้า) แยกจาก **ออนไลน์/ออฟไลน์** (ping connectivity — สีเขียว/แดง) |
| **Ping** | **`GET /cameras/{id}/ping`** — RTSP **DESCRIBE** / HTTP **HEAD** (ไม่ใช่ TCP-only); รัน **อัตโนมัติ** หลังโหลดรายการ/บันทึก dialog (ข้าม `browser` / `file`) |
| **Add / Edit กล้อง** | สวิตช์ **เปิดใช้งานกล้อง**; ทดสอบสตรีมสดใน dialog (`CameraStreamPreviewComponent`); **จับภาพ/อัปโหลด snapshot** → `POST /cameras/{id}/preview-image`; toast เมื่อ **`pipelines_stopped > 0`** หลังแก้ URL |

**Snapshot บนการ์ด:** เก็บที่ volume **`camera_previews`**, เสิร์ฟ static **`/camera-previews/`** — Angular ใช้ **`resolveApiMediaUrl()`**

**Retention:** orphan-only ใน `app/services/retention_policy.py` (reuse `snapshots_days`) — ลบไฟล์ใต้ `CAMERA_PREVIEW_DIR` ที่**ไม่**ถูก `cameras.preview_image_url` อ้างอิงและเก่ากว่า cutoff; ไม่ลบไฟล์ที่ยังผูกกล้อง

**Video wall / Live กับกล้อง `browser`:** ฝังส่งฟีดด้วย **`inline-browser-webcam-push`** + canvas encode — ดูข้อ **4**

---

## 3. แก้ Stream URL / ปิดใช้งานกล้อง

| การกระทำ | ผล |
|----------|-----|
| แก้ **`stream_url`** หรือ **`protocol`** | **`stop_running_pipelines_for_camera`** — หยุด pipeline ที่ `running` ของกล้องนี้; response **`pipelines_stopped`**; ต้อง **Start pipeline ใหม่** ที่หน้า Pipelines |
| ตั้ง **`is_active = false`** | หยุด pipeline ที่รันอยู่ + **`vision_service.start_pipeline`** ปฏิเสธการ Start ใหม่ |
| Ping หลังแก้ URL | ใช้ URL ลatesสุดจาก DB — path RTSP ผิดควรได้ `online: false` (`error: rtsp_404`) |

---

## 4. MediaMTX และการเลือก URL (ตัวอย่างจากการตั้งค่าจริง)

MediaMTX มักแยก **พอร์ต/โปรโตคอล** ตามประเภทลูกข่าย:

| ประเภท | ตัวอย่าง | ใช้กับ Worker / OpenCV? |
|--------|----------|---------------------------|
| **WebRTC** (เบราว์เซอร์) | `http://<host>:8889/cam01/` | **ไม่เหมาะ** — เป็นหน้า WebRTC ไม่ใช่สตรีมดิบสำหรับ `VideoCapture` |
| **HLS** | `http://<host>:8888/cam01/index.m3u8` | **ได้บ่อยครั้ง** — ตั้ง `protocol` = **http** และใส่ URL เต็มถึง `.m3u8` |
| **RTSP** (แนะนำสำหรับ AI) | `rtsp://<host>:8554/cam01` | **แนะนำ** — ตั้ง `protocol` = **rtsp** |

คำว่า **`rtsp://127.0.0.1:8554/cam01`** ใช้ได้เฉพาะเมื่อ **Worker รันบนเครื่องเดียวกับ MediaMTX** เท่านั้น  
ถ้า Worker อยู่ใน **Docker คนละเครื่อง** ต้องใช้ IP/hostname ที่ container **มองเห็นจริง**

**ข้อควรระวัง ping:** TCP ไป `host:port` อย่างเดียวอาจยัง **online** แม้ path ผิด — ระบบใช้ RTSP DESCRIBE แล้ว แต่ gateway บางตัวตอบ 200 ทุก path; **ทดสอบสตรีมจริง** ใช้ dialog **Play** หรือ Start pipeline

---

## 5. โปรโตคอล `browser` (มือถือ / เว็บแคมผ่านเบราว์เซอร์)

1. **สร้างกล้อง** — `protocol: "browser"`, `stream_url` ว่างได้ → API สร้าง **`browser://{uuid}`** + meta Redis
2. **หน้า Ingest** — **`/app/cameras/ingest/{uuid}`** → **`WS /api/v1/ws/browser-ingest/{uuid}?token=...`**
3. **Pipeline** — Worker อ่านจาก **`ai_vision:browser_ingest:{uuid}`**

ใน dialog แก้ไข: พรีวิวสดผ่าน **`InlineBrowserWebcamPushComponent`** + **`captureFrame()`** สำหรับ snapshot (ไม่ใช้ worker RTSP preview)

---

## 6. โปรโตคอล `file` และอัปโหลด VOD

1. สร้างกล้อง `protocol: "file"`  
2. **`POST /api/v1/cameras/{camera_id}/stream-upload`** → volume **`camera_streams`**  
3. Start pipeline — Worker เปิดไฟล์จาก path ที่ mount ร่วมกัน

---

## 7. Worker — พฤติกรรมเมื่อเปิดสตรีมไม่ได้

- ลองเปิดซ้ำจำกัดจำนวนครั้ง แล้ว **หยุดงาน**
- สำหรับ RTSP/HTTP: **`hw_video_capture.open_capture()`** (PyAV+NVDEC เมื่อ **`ENABLE_HW_DECODE=1`**) หรือ OpenCV fallback

---

## 8. เอกสารที่เกี่ยวข้อง

- [อ้างอิง-API-และ-WebSocket.md](./อ้างอิง-API-และ-WebSocket.md) — ตาราง endpoint + WebSocket  
- [ตัวแปรสภาพแวดล้อม-Redis-และ-Worker.md](./ตัวแปรสภาพแวดล้อม-Redis-และ-Worker.md) — Redis / Worker / volumes  
- [การแก้ปัญหาเบื้องต้น.md](./การแก้ปัญหาเบื้องต้น.md) — pipeline / worker ทั่วไป

**หน้า Pipelines (`/app/pipelines`):** ตั้ง ROI, bulk, duplicate, export CSV — chip ไปป์ไลน์จากหน้านี้ชี้ `?camera_id=`. รายละเอียดครบ: [**ไปป์ไลน์-UX-และ-ROI.md**](./ไปป์ไลน์-UX-และ-ROI.md)
