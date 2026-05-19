# กล้อง — พรีวิว (ไม่มี Pipeline) และการเลือก URL สตรีม

เอกสารนี้อธิบายโฟลว์ **พรีวิวกล้อง** ใน IVAP และวิธีใส่ URL ให้ **Inference Worker** เปิดสตรีมได้จริง (รวมกรณีใช้ **MediaMTX** หรือ NVR อื่น)

---

## 1. โฟลว์ระบบ (มาตรฐานโปรเจ็กต์)

1. **Frontend** — เรียก `POST /api/v1/cameras/preview/start` (body: `stream_url`, `protocol`) → ได้ `preview_session_id`  
   - `company_admin`: ใช้บริษัทจาก JWT  
   - `superadmin`: ต้องส่ง query **`company_id`**  
   - **`protocol=browser`** — API ตอบ **400** (Worker/OpenCV ไม่รองรับ); ใช้หน้า **Ingest** + pipeline แทน — UI รายการกล้องแสดงคำอธิบายแทนปุ่มเริ่มพรีวิว RTSP
2. **API** — เขียน meta ลง Redis (`ai_vision:camera_preview_meta:{session_id}`) แล้ว enqueue งานไป **`ai_vision:task_queue`**
3. **Worker** — รับ `action: camera_preview_start` เปิดสตรีมด้วย OpenCV แล้ว publish เฟรม JPEG ไป **`ai_vision:stream:preview:{session_id}`**
4. **API WebSocket** — `WS /api/v1/ws/camera-preview/{session_id}?token=<JWT>` subscribe Redis แล้วส่ง bytes ไปเบราว์เซอร์
5. **หยุด** — `POST /api/v1/cameras/preview/{session_id}/stop` → ลบ meta + enqueue `camera_preview_stop` → ตอบ **200** พร้อม `{ "stopped": true, "preview_session_id": "..." }`

**หมายเหตุ:** พรีวิวต้องมี **Worker รันอยู่** และ Worker ต้อง **เข้าถึง `stream_url` ได้จากเครือข่ายของมันเอง** (ไม่ใช่แค่เครื่องที่เปิดเว็บ)

---

## 2. หน้า UI (`/app/cameras`)

| ตำแหน่ง | พฤติกรรม |
|---------|----------|
| **มุมมองการ์ด** | พรีวิว **ฝังทุกการ์ดพร้อมกัน** — สตรีม **`http://` / `https://`** เล่นในเบราว์เซอร์ด้วย **`app-media-player` html5** (รวม **HLS `.m3u8`** ผ่าน **hls.js** ใน `Html5VideoSurfaceComponent`); **RTSP / แหล่งที่ต้องใช้ Worker** — แตะกรอบ “พรีวิวผ่าน Worker” แล้วค่อยเรียก `preview/start` + มีปุ่มหยุด; **`autoStartPreview`** บนการ์ด = `true` เฉพาะกล้อง http(s) เพื่อไม่เปิด session worker ทุกใบพร้อมกัน; **ไม่**เปิด dialog แก้ไขเมื่อคลิกการ์ดทั้งใบ (แก้ไขด้วยปุ่มดินสอ) |
| **มุมมองตาราง** | ปุ่ม play เปิด **dialog พรีวิว** — เริ่มพรีวิวอัตโนมัติเช่นกัน |
| **Add / Edit กล้อง** | บล็อกทดสอบพรีวิวใน dialog — `CameraStreamPreviewComponent`; ซ่อนเมื่อ protocol **`browser`** (ไม่ใช้ Worker RTSP preview) |

**หมายเหตุ HLS บนการ์ด:** ต้องไม่ถูกบล็อกด้วย **CORS** จากโดเมนสตรีม; ถ้า URL ไม่ลงท้าย `.m3u8` แต่เป็น HLS จริง สามารถส่ง **`html5HlsMode='force'`** ที่ `app-media-player` ได้ (ดู `.cursor/rules/angular-frontend.mdc`)

**Video wall / Live กับกล้อง `browser`:** ฝังส่งฟีดในแอปด้วย **`inline-browser-webcam-push`** + canvas encode (ไม่บังคับไปหน้า Ingest อย่างเดียว); รายละเอียด ingest URL ยังอ้างอิงข้อ **4** ด้านล่าง

---

## 3. MediaMTX และการเลือก URL (ตัวอย่างจากการตั้งค่าจริง)

MediaMTX มักแยก **พอร์ต/โปรโตคอล** ตามประเภทลูกข่าย:

| ประเภท | ตัวอย่าง | ใช้กับ Worker / OpenCV? |
|--------|----------|---------------------------|
| **WebRTC** (เบราว์เซอร์) | `http://<host>:8889/cam01/` | **ไม่เหมาะ** — เป็นหน้า WebRTC ไม่ใช่สตรีมดิบสำหรับ `VideoCapture` |
| **HLS** | `http://<host>:8888/cam01/index.m3u8` | **ได้บ่อยครั้ง** — ตั้ง `protocol` = **http** และใส่ URL เต็มถึง `.m3u8` |
| **RTSP** (แนะนำสำหรับ AI) | `rtsp://<host>:8554/cam01` | **แนะนำ** — ตั้ง `protocol` = **rtsp** |

คำว่า **`rtsp://127.0.0.1:8554/cam01`** ใช้ได้เฉพาะเมื่อ **Worker รันบนเครื่องเดียวกับ MediaMTX** เท่านั้น  
ถ้า Worker อยู่ใน **Docker คนละเครื่อง** ต้องใช้ IP/hostname ที่ container **มองเห็นจริง** เช่น `rtsp://183.89.247.197:8554/cam01` (ยืนยันพอร์ต RTSP ใน `mediamtx.yml`)

---

## 4. โปรโตคอล `browser` (มือถือ / เว็บแคมผ่านเบราว์เซอร์)

ใช้เมื่อไม่มี RTSP แต่ต้องการให้ผู้ใช้เปิดกล้องจากเบราว์เซอร์ (JWT เหมือนแอป — ไม่ใช่ลิงก์สาธารณะแบบไม่ล็อกอิน)

1. **สร้างกล้อง** — `protocol: "browser"`, `stream_url` ว่างได้ → API สร้าง `stream_url` เป็น **`browser://{uuid}`** และเขียน meta ลง Redis **`ai_vision:browser_feed_meta:{uuid}`** (TTL 24 ชม.; ต่ออายุเมื่อเปิด WS ingest)
2. **หน้า Ingest** — เปิด **`/app/cameras/ingest/{uuid}`** ขณะล็อกอิน → อนุญาตกล้อง → **Start sending** — ส่ง JPEG ทาง **`WS /api/v1/ws/browser-ingest/{uuid}?token=...`**
3. **Pipeline** — Start pipeline ของกล้องนี้ตามปกติ — **Inference Worker** อ่านเฟรมจากคิว **`ai_vision:browser_ingest:{uuid}`** (`BRPOP`) แทน OpenCV RTSP; สตรีมผลลัพธ์ไป **`ai_vision:stream:{pipeline_id}`** เหมือนกล้องประเภทอื่น

**ข้อจำกัด:** ใน production ควรใช้ **HTTPS + WSS** เพื่อให้ `getUserMedia` ทำงาน (ยกเว้น localhost) — ดู [การแก้ปัญหาเบื้องต้น.md](./การแก้ปัญหาเบื้องต้น.md) §2.1

**พรีวิวแบบ worker (RTSP)** กับกล้อง `browser` — ใน dialog แก้ไขกล้อง UI **ซ่อน**บล็อกพรีวิว RTSP; ในรายการกล้อง / dialog พรีวิวแสดงข้อความชี้ไปหน้า Ingest (ไม่เรียก `preview/start`)

---

## 5. โปรโตคอล `file` และอัปโหลด VOD

สำหรับทดสอบหรือแหล่งที่ไม่มี RTSP:

1. สร้างกล้องด้วย `protocol: "file"` (หรือแก้ไขกล้องเดิม)  
2. เรียก **`POST /api/v1/cameras/{camera_id}/stream-upload`** (multipart ไฟล์วิดีโอ) — API บันทึกลง volume **`camera_streams`** และตั้ง `stream_url` เป็น path ที่ **Worker อ่านได้** (ต้อง mount volume เดียวกันกับบริการ `worker`)  
3. สตาร์ต pipeline ตามปกติ — Worker ใช้ OpenCV เปิดไฟล์เหมือนแหล่งวิดีโอในเครื่อง

**พรีวิวกล้อง** กับ URL แบบ `file` ยังต้องให้ Worker เข้าถึง path ได้จริงเช่นเดียวกับ RTSP/HLS

ตรวจ path ว่าพร้อมรับ source:

```bash
curl http://127.0.0.1:9997/v3/paths/list
```

---

## 6. Worker — พฤติกรรมเมื่อเปิดสตรีมไม่ได้

- ลองเปิดซ้ำจำกัดจำนวนครั้ง แล้ว **หยุดงาน** (ไม่ลูปทุก 2 วินาทีนาน ๆ)  
- ลำดับการเปิด: สำหรับ `rtsp` / `http` / `https` จะลอง **`CAP_FFMPEG`** ก่อนเมื่อ build รองรับ

---

## 7. เอกสารที่เกี่ยวข้อง

- [อ้างอิง-API-และ-WebSocket.md](./อ้างอิง-API-และ-WebSocket.md) — ตาราง endpoint + WebSocket  
- [ตัวแปรสภาพแวดล้อม-Redis-และ-Worker.md](./ตัวแปรสภาพแวดล้อม-Redis-และ-Worker.md) — Redis / Worker  
- [การแก้ปัญหาเบื้องต้น.md](./การแก้ปัญหาเบื้องต้น.md) — pipeline / worker ทั่วไป
