# อ้างอิง API และ WebSocket

คำนำหน้าเส้นทางทั้งหมดของ REST คือ **`/api/v1`** (ยกเว้น health/metrics ที่รากแอป)

แหล่งอ้างอิงหลักฉบับโต้ตอบ: **`http://<host>:8000/docs`** (OpenAPI / Swagger)

---

## 1. Authentication (`/api/v1/auth`)

| Method | Path | สิทธิ์ | คำอธิบาย |
|--------|------|--------|-----------|
| POST | `/auth/login` | สาธารณะ | Login — มี rate limit **5 ครั้ง/นาที** |
| POST | `/auth/register` | superadmin | สร้างผู้ใช้ |
| GET | `/auth/me` | ล็อกอินแล้ว | ข้อมูลผู้ใช้ปัจจุบัน (ใช้ `UserResponse.from_user()` — รวม `has_face_enrolled`) |

การยืนยันตัวตน REST: header **`Authorization: Bearer <JWT>`**

---

## 2. Superadmin (`/api/v1/superadmin`)

| Method | Path | คำอธิบาย |
|--------|------|-----------|
| GET | `/superadmin/companies` | รายการบริษัททั้งหมด |
| POST | `/superadmin/companies` | สร้างบริษัท |
| GET | `/superadmin/companies/{company_id}` | รายละเอียดบริษัท |
| PUT | `/superadmin/companies/{company_id}` | แก้ไขบริษัท |
| GET | `/superadmin/users` | **superadmin** — รายการผู้ใช้ทั้งแพลตฟอร์ม; query: `company_id`, `role` (filter ตาม **RBAC role code** — รองรับ custom role), `q`, `skip`, `limit`; คืน **`assigned_role_code`** / **`assigned_role_name`** |
| GET | `/superadmin/observability` | สรุป Redis / คิว (สำหรับหน้า Superadmin — ดู `observability_service`) |
| POST | `/superadmin/models` | สร้าง `AIModel` ระดับแพลตฟอร์ม — body `company_id` **optional**; ไม่ส่ง / ว่าง = สร้าง**หลายแถว** (ทุก `Company`); ตอบ **201 + array**; `file_path` แนว normalize `/models/…` → `/app/models_store/…` |
| GET | `/superadmin/models` | รายการโมเดล (กรอง `model_files.is_ai_model_visible_in_ui` คล้าย `GET /ai-models` ก่อน paginate) |
| PUT | `/superadmin/models/{model_id}` | แก้ไขโมเดล — เมื่อเปลี่ยนน้ำหนัก ระบบเก็บเวอร์ชันเก่าและชี้ path ใหม่แบบไม่ทับไฟล์ (`ai_model_versioning`) |
| POST | `/superadmin/models/upload-weight` | อัปโหลดไฟล์น้ำหนัก (multipart) + อัปเดต `file_path` ของโมเดลระดับแพลตฟอร์ม — ชื่อไฟล์มี UUID |
| GET | `/superadmin/models/{model_id}/versions` | รายการเวอร์ชันน้ำหนักย้อนหลังของโมเดลนั้น |

**Feature flags** และ **Audit logs** อยู่ภายใต้ prefix เดียวกัน — รายละเอียด endpoint, query, response schema และหน้า UI ดู **§14** และ **§16** (แหล่งเดียว ไม่ซ้ำในตารางนี้)

---

## 3. Users (`/api/v1/users`)

| Method | Path | สิทธิ์โดยสรุป | คำอธิบาย |
|--------|------|----------------|-----------|
| GET | `/users` | `users:read` | รายการผู้ใช้ — **superadmin ต้องส่ง query `company_id`**; คืน **`assigned_role_code`** / **`assigned_role_name`** (RBAC assignment) นอกจาก legacy `role` |
| GET | `/users/{user_id}` | ล็อกอินแล้ว | รายละเอียด — enrich role เหมือน list |
| PUT | `/users/me` | ล็อกอินแล้ว | แก้ **`full_name`** ของตัวเอง — audit `user.update_self` (ไม่ต้อง `users:write`) |
| POST | `/users` | `users:write` | สร้างผู้ใช้ (legacy `role` ใน body ยังใช้ได้) |
| PUT | `/users/{user_id}` | `users:write` | แก้ผู้ใช้ (admin) — **role จริง** กำหนดผ่าน **`PUT /enterprise/rbac/users/{id}/assignment`** |
| DELETE | `/users/{user_id}` | `users:write` | ลบแบบ soft — ตั้ง `is_active = false` |
| POST | `/users/{user_id}/face` | `users:write` | อัปโหลดรูปลงทะเบียนใบหน้า (embedding) |
| POST | `/users/{user_id}/face/enroll` | `users:write` | **alias** เดียวกับ `/face` |
| DELETE | `/users/{user_id}/face` | `users:write` | ล้าง **`face_embedding`** |

การตอบกลับรายการ/รายละเอียดผู้ใช้รวม **`has_face_enrolled`**, **`assigned_role_code`**, **`assigned_role_name`**

**กำหนด role:** ใช้ **`PUT /enterprise/rbac/users/{user_id}/assignment`** (ดู §13b) — ห้ามเปลี่ยน role ตัวเอง

**แคชผู้ใช้:** `get_current_user` อ่าน Redis คีย์ **`ai_vision:current_user:{user_id}`** (TTL **`CURRENT_USER_CACHE_TTL_SECONDS`**) — เมื่อแก้ไข/ลบผู้ใช้หรือเปลี่ยน role assignment จะเรียก **`invalidate_cached_user`**

---

## 3b. AI Models ต่อบริษัท (`/api/v1/ai-models`)

| Method | Path | สิทธิ์ | คำอธิบาย |
|--------|------|--------|-----------|
| GET | `/ai-models` | company_admin / superadmin | รายการ `AIModel` ของบริษัท — superadmin ต้องมี query **`company_id`**; รายการที่ออก**กรอง**ด้วย `model_files` (น้ำหนัก yolov8 ฯลฯ ต้องมีไฟล์บน `models/` / mount **`MODELS_STORE_DIR`**); แต่ละแถวมี **`class_list`** จาก `config.classes` เมื่อมี; ถ้ายังไม่มีโมเดลประเภทใบหน้า (`insightface` / `face_recognition` / `face`) ระบบอาจสร้างแถว **InsightFace** (`buffalo_l`) อัตโนมัติ (ดู `camera_service.list_ai_models`) |
| PUT | `/ai-models/{model_id}` | company_admin / superadmin | แก้ไขโมเดลของบริษัท — superadmin ต้องมี **`company_id`**; การเปลี่ยนน้ำหนักใช้ versioning ไม่ทับไฟล์เดิม |
| POST | `/ai-models/upload-weight` | company_admin / superadmin | อัปโหลดน้ำหนัก (multipart) + อัปเดต `file_path` — superadmin ต้องมี **`company_id`** |
| GET | `/ai-models/{model_id}/versions` | company_admin / superadmin | เวอร์ชันน้ำหนักย้อนหลัง — superadmin ต้องมี **`company_id`** |
| POST | `/ai-models/{model_id}/versions/compare` | `models:read` | เมื่อ registry cutover เปิด จะเทียบเวอร์ชันผู้สมัครกับเวอร์ชันที่ใช้งานของ `modelKey` เดียวกันผ่าน `POST /v1/models/{modelKey}/compare`; ถ้า core ปิดหรือยังไม่มีสองเวอร์ชัน คืน `available=false` |
| POST | `/ai-models/{model_id}/evaluate` | `models:write` | คิวประเมินบนชุดข้อมูล; ถ้าส่ง **`dataset_version_id`** worker อ่าน `storage_path` ของสแนปช็อตนั้น |
| GET | `/ai-models/{model_id}/evaluations` | `models:read` | รายการผลประเมิน รวม `metrics`, `per_class`, `class_names` |

โมเดลสำหรับ superadmin: **`GET /superadmin/models`** คือ global list — แต่ละแถวยังผูก `company_id` ตาม schema; **`POST`** อาจสร้างหลายแถวเมื่อสร้าง “ทุกบริษัท” — หน้า tenant **`/app/ai-models?company_id=`** ใช้ชุด API เดียวกับ company admin (รวมอัปโหลด / เวอร์ชัน)

**หมายเหตุ:** ตำแหน่งเก็บไฟล์บนเครื่อง/เทสตั้งค่า **`MODELS_STORE_DIR`** ให้สอดคล้อง `app.utils.model_files.get_models_store_dir` (ดู [ตัวแปรสภาพแวดล้อม-Redis-และ-Worker.md](./ตัวแปรสภาพแวดล้อม-Redis-และ-Worker.md) ถ้ามีการอ้างอิง)

---

## 4. Locations (`/api/v1/locations`)

| Method | Path | หมายเหตุ |
|--------|------|-----------|
| GET | `/locations` | |
| POST | `/locations` | |
| GET | `/locations/{location_id}` | |
| PUT | `/locations/{location_id}` | |
| DELETE | `/locations/{location_id}` | |
| POST | `/locations/{location_id}/floor-plan` | **E-Map** — multipart รูปแผนชั้น; บันทึกไฟล์ใต้ volume `floor_plans` แล้วตั้ง `map_image_url` (เสิร์ฟผ่าน `GET /floor-plans/...` ที่รากแอป) |

---

## 5. Cameras (`/api/v1/cameras`)

| Method | Path | หมายเหตุ |
|--------|------|-----------|
| POST | `/cameras` | สร้างกล้อง (`stream_url`, `protocol`) — `protocol` รองรับ **`file`** (VOD หลัง `stream-upload`) และ **`browser`** (มือถือ/เว็บแคม: `stream_url` ว่างได้ → API สร้าง `browser://{uuid}` + meta Redis; ต้องมี **Redis** ใน `create_camera`) |
| POST | `/cameras/batch` | นำเข้าเป็นกลุ่ม (เช่น CSV ตาม schema ที่ API กำหนด) |
| GET | `/cameras` | รายการแบบ paginate — **`CameraListResponse`** (`items` + `total`); query: `q`, `protocol`, `is_active`, `skip`, `limit` |
| GET | `/cameras/{camera_id}` |
| PUT | `/cameras/{camera_id}` | อัปเดตกล้อง — คืน **`pipelines_stopped`** (จำนวน pipeline ที่ stop เมื่อเปลี่ยน `stream_url`/`protocol` หรือปิด `is_active`) |
| DELETE | `/cameras/{camera_id}` |
| GET | `/cameras/{camera_id}/ping` | ตรวจ reachability ของ stream URL — **`check_stream_reachability`** (RTSP DESCRIBE / HTTP HEAD) → `{ online, latency_ms, check?, error? }` |
| POST | `/cameras/{camera_id}/preview-image` | อัปโหลด JPEG/PNG snapshot สำหรับ grid card → ตั้ง **`preview_image_url`** (volume **`camera_previews`**, static **`/camera-previews/`**) |
| POST | `/cameras/{camera_id}/stream-upload` | อัปโหลดไฟล์วิดีโอ (multipart) ไป volume **`camera_streams`** แล้วตั้ง `stream_url` เป็น path ที่ Worker อ่านได้ — ใช้คู่กับ `protocol=file` |
| POST | `/cameras/preview/start` | พรีวิวแบบไม่มี pipeline — body: `stream_url`, `protocol` (รวมใน schema กับ `browser` แต่ **`protocol=browser` → 400** — ไม่รองรับ Worker/OpenCV; ใช้หน้า ingest); superadmin ต้องมี `?company_id=`; rate limit 15/min |
| POST | `/cameras/preview/{session_id}/stop` | หยุด session — ตอบ **200** + JSON `{ "stopped": true, "preview_session_id": "..." }`; ไม่มี session → **404** |
| GET | `/cameras/{camera_id}/recordings` | **Playback** — คืน **`RecordingListResponse`** (`items`: `RecordingChunk[]`, `total`); query บังคับ `date` (YYYY-MM-DD สำหรับโฟลเดอร์ไฟล์); ทางเลือก `start_date` + `end_date` (ISO 8601 คู่กัน) กรองคลิปจาก event; **`source`**: `all` (ค่าเริ่ม — รวมโฟลเดอร์ + event) \| **`db`** (เฉพาะ event/DB — ไม่สแกนโฟลเดอร์) \| `filesystem`; `skip`, `limit` (1–500); แคช Redis ต่อหน้ารวม `source`; แต่ละรายการมี `source` (`filesystem` \| `event`), `event_id`, `event_type`, `created_at` (เมื่อเป็น event) |


รายละเอียดการเลือก URL (MediaMTX / RTSP / HLS / WebRTC) ดู **[กล้อง-พรีวิวและ-URL-สตรีม.md](./กล้อง-พรีวิวและ-URL-สตรีม.md)**

---

## 6. Pipelines (`/api/v1/pipelines`)

| Method | Path |
|--------|------|
| POST | `/pipelines` |
| GET | `/pipelines` | รายการแบบ paginate — query: `q`, `status`, **`camera_id`**, **`location_id`**, **`has_roi`**, **`has_schedule`** (bool), `sort_by`, `sort_dir`, `skip`, `limit`; response รวม **`summary`** (running/stopped/error/total) และ **`last_error_message`** ต่อแถว |
| GET | `/pipelines/{pipeline_id}` |
| PUT | `/pipelines/{pipeline_id}` |
| POST | `/pipelines/{pipeline_id}/start` | ตรวจทรัพยากรแล้ว enqueue ไป worker |
| POST | `/pipelines/{pipeline_id}/stop` |

**`ai_config` ตอนสร้าง/อัปเดต (สรุป):** ตรวจโดย `validate_pipeline_ai_config` — รวม `models[]` (cascade), `roi_rect` / `roi_polygon`, `schedule`, **`event_label_mode`** (`any` / `include` / `exclude`) + **`event_labels`** (array, กรอง class วัตถุ/PPE ก่อน `should_trigger_event` ฝั่ง worker; ใบหน้าใช้ `face_alert_mode` แยก; จับคู่แบบ case-insensitive). แถว cascade เก็บค่ากฎได้ เช่น `tracker` (`bytetrack`), `line`, `polygon`, `min_count`, `min_seconds`, `labels`. Worker นับคนข้ามเส้นด้วยปลั๊กอิน `people_counting` แล้วส่ง `event_type=count_updated`. กฎ `smoking_identity` ผูกกล่อง `smoking`/`cigarette` กับใบหน้าที่จับคู่แล้วในเฟรมเดียวกันหลัง identity; อีเวนต์นั้นเป็น `smoking_detected` และ detection มี `matched_user` / `identity` (`Unknown` เมื่อไม่มีใบหน้า) แม้เฟรมมีใบหน้าด้วย

---

## 7. Events (`/api/v1/events`)

| Method | Path | คำอธิบาย |
|--------|------|-----------|
| GET | `/events` | รายการอีเวนต์ — query: `company_id` (superadmin), `pipeline_id`, **`camera_id`** (UUID), `event_type`, `status`, `start_date`, `end_date`, **`q`** (คำค้น — `ilike` กับ `event_type` และคอลัมน์ **`payload_text`** แบบ persisted; migration **007** + ดัชนี `pg_trgm`), `skip`, `limit`. ตอบกลับ **`EventListResponse`**: `items`, `total`, **`summary`** (`total` / `pending` / `handled` / `dismissed` ตามตัวกรองเดียวกัน — ไม่จำกัดแค่หน้า pagination). `event_type` ของกฎรวม `count_updated` และ `smoking_detected`; payload detection สูบบุหรี่อาจมี `matched_user` แม้ `event_type` ไม่ใช่ `face_recognition` |
| GET | `/events/faces` | อีเวนต์ `face_recognition` เท่านั้น — query และ **`summary`** เหมือน `/events` |
| GET | `/events/pending-count` | จำนวนอีเวนต์ `pending` ทั้ง tenant (ไม่รวม `PIPELINE_*`) — badge แดชบอร์ด |
| GET | `/events/{event_id}` | รายละเอียด — ฟิลด์ enriched เหมือนรายการใน list |
| PUT | `/events/{event_id}/handle` | อัปเดตสถานะ `handled` / `dismissed` (admin+) |
| POST | `/events/bulk-handle` | อัปเดตสถานะหลายรายการ (เฉพาะ `pending`) |
| POST | `/events/bulk-delete` | ลบตาม `event_ids` หรือช่วงวันที่ + ตัวกรอง (admin+) — ลบไฟล์ snapshot/clip ได้ |

**ฟิลด์ใน `EventResponse` (นอกจากคอลัมน์ DB):**

| ฟิลด์ | คำอธิบาย |
|--------|-----------|
| `camera_name` | ชื่อกล้องจาก JOIN `cameras` |
| `pipeline_label` | สตริงอ่านง่าย เช่น `Main Gate → YOLOv8m` |
| `handled_by_name` | ชื่อผู้ใช้ที่ handle/dismiss |
| `snapshot_thumbnail_url` | URL รูปย่อ `/snapshots/{stem}_thumb.jpg` เมื่อ worker/API สร้างไฟล์บนดิสก์แล้ว — ไม่มีไฟล์ → `null` (UI fallback ไป `snapshot_url`) |

ฟิลด์หลักจาก DB: `event_type`, **`camera_id`**, `payload`, `snapshot_url`, `clip_url`, `confidence`, `status`, `handled_by`, `handled_at`, `created_at` — WebSocket `/ws/events` และ worker รวม `camera_id` เมื่อทราบ. **`snapshot_url` / `clip_url`** มักเป็น path สัมพัทธ์; Angular ใช้ **`resolveApiMediaUrl()`** ก่อน `<img>` / `<video>`. Worker สร้าง **`{filename}_thumb.jpg`** คู่ snapshot ใหม่ (`app/utils/snapshot_thumbnails.py`, `pipeline_runner`)

---

## 8. Algorithms (`/api/v1/algorithms`)

| Method | Path |
|--------|------|
| GET | `/algorithms` | รายการ — ไม่ cache เพราะผลต่างกันตามบริษัท. แต่ละแถวมี **`runtime_ready`**: ชนิดใบหน้าเป็นจริง; YOLO เป็นจริงเมื่อบริษัทมีโมเดลที่เปิดใช้และมีไฟล์น้ำหนักสำหรับรหัสนั้น หรือโมเดลฐานตรวจได้; `custom_logic` เป็นจริงเฉพาะรหัสที่มีปลั๊กอินใน worker รวม `text_recognition` ที่อ่านข้อความผ่าน core OCR |
| GET | `/algorithms/categories` |
| GET | `/algorithms/{code}` | รวม `runtime_ready` และ `config_schema` |
| POST | `/algorithms` | มักจำกัด superadmin (ดู OpenAPI) |
| PUT | `/algorithms/{code}` |

---

## 9. Settings (`/api/v1/settings`)

| Method | Path | คำอธิบาย |
|--------|------|-----------|
| GET | `/settings` | ตั้งค่าบริษัทรวม (รวม `notification_channels` JSONB — เช่น `telegram`, `email`, `discord_webhook_url`) |
| PUT | `/settings/notifications` | เปิด/ปิดการแจ้งเตือน, LINE token, Webhook URL, และ **`notification_channels`** — merge key ที่ส่งมา; ค่า **`null` ลบ key** ใน JSONB (เคลียร์ telegram/discord ได้) — อีเมล: `email: { "enabled": true, "recipients": ["a@x.com"] }` + SMTP ระดับแพลตฟอร์ม (`SMTP_*` ใน env ของ API — ดู `backend/.env.example`) |
| PUT | `/settings/ai-config` | ค่า default AI / JSONB |
| GET | `/settings/sound-registry` | ทะเบียนเสียงอีเวนต์ของ tenant — ผู้ใช้ที่ล็อกอินอ่านได้ คืน `default_sound`, `by_type`, `custom_sounds`, `toast_seconds` (ค่าเริ่ม 9), `toast_by_type` |
| PUT | `/settings/sound-registry` | `settings:write` — merge เฉพาะฟิลด์ที่ส่ง; `by_type` / `toast_by_type` ค่า `null` ลบ override; `toast_seconds` และค่ารายประเภทต้องอยู่ช่วง 3–30 มิฉะนั้น 422 |

รายละเอียด **API Keys** (รวมแท็บใน `/app/settings`) ดู **§13** เท่านั้น

---

## 10. AI Studio (`/api/v1/ai-studio`)

| Method | Path | สิทธิ์โดยสรุป |
|--------|------|----------------|
| POST | `/ai-studio/playground/image` | ล็อกอิน — **API** เขียนเฟรมลง volume **`playground/pending/`** แล้ว **`RPUSH`** คิว Redis **`ai_vision:playground_queue`**; **Inference Worker** (`worker.playground_consumer`) รัน YOLO/InsightFace แล้วเขียนภาพ annotate + **`SET`** ผลที่ **`ai_vision:playground_result:{job_id}`**; API รอผล (timeout ตั้งจาก **`PLAYGROUND_JOB_TIMEOUT_SEC`** ใน env — ดู [ตัวแปรสภาพแวดล้อม-Redis-และ-Worker.md](./ตัวแปรสภาพแวดล้อม-Redis-และ-Worker.md)) — ถ้าไม่มี worker หรือ volume ไม่แชร์ → **504**; inference error → **400** + `detail`. `source_kind` รับ `image`, `webcam`, หรือ `camera` |
| POST | `/ai-studio/playground/video` | ล็อกอิน — API ถอดเฟรมแรกด้วย OpenCV แล้วใช้คิวเดียวกับ `/playground/image` |
| GET | `/ai-studio/models/compare` | `ai_studio:read` — query `left_id`, `right_id` คืนชื่อ เวอร์ชัน `class_list` และ evaluation ล่าสุดที่ `status=completed` ของแต่ละโมเดล; ถ้ายังไม่มีผล `evaluation` เป็น `null`; โมเดลเดียวกันทั้งสองฝั่งได้ **400** `compare_models_must_differ`; superadmin ส่ง query **`company_id`** เพื่อระบุบริษัท |
| POST | `/ai-studio/datasets` | admin+ |
| GET | `/ai-studio/datasets` |
| GET | `/ai-studio/datasets/{dataset_id}` |
| POST | `/ai-studio/datasets/{dataset_id}/images` | admin+ — อัปโหลดหลายไฟล์ |
| GET | `/ai-studio/datasets/{dataset_id}/versions` | รายการสแนปช็อตชุดข้อมูล |
| POST | `/ai-studio/datasets/{dataset_id}/versions` | admin+ — คัดลอกสำเนาทำงานไป `versions/v_<ts>/` |
| POST | `/ai-studio/datasets/{dataset_id}/versions/{version_id}/restore` | `ai_studio:write` — บันทึกสำเนาทำงานปัจจุบันเป็นสแนปช็อต `pre_restore` แล้วคัดลอกไฟล์จากเวอร์ชันนั้นกลับ โดยไม่ลบโฟลเดอร์ `versions/` จากนั้นจัดทำดัชนีแกลเลอรีใหม่ |
| GET | `/ai-studio/datasets/{dataset_id}/classes` | ชื่อคลาสจาก `data.yaml` ของสำเนาทำงาน |
| PUT | `/ai-studio/datasets/{dataset_id}/classes` | admin+ — เขียน `names` และ `nc` ลง `data.yaml` |
| GET | `/ai-studio/dataset-images/{image_id}/file` | ไฟล์รูปสำหรับหน้า annotate และ gallery (ต้องล็อกอิน) |
| DELETE | `/ai-studio/datasets/{dataset_id}` | admin+ |
| POST | `/ai-studio/train` | admin+ — สร้างงานฝึก (enqueue `ai_vision:training_queue`); รับ **`dataset_version_id`** ถ้าไม่ส่งใช้สแนปช็อตล่าสุด และถ้ายังไม่มีจะสร้างสแนปช็อตก่อนคิว; `config.classes` ถูกแช่ไว้ในงาน |
| GET | `/ai-studio/train` | รายการงาน — แต่ละแถวมี **`dataset_name`**, **`dataset_version_id`**, **`dataset_version_label`**, **`class_list`**, **`dataset_removed`**, **`resume_available`** |
| GET | `/ai-studio/train/{job_id}` | รายละเอียดงาน รวม **`class_list`** |
| POST | `/ai-studio/train/{job_id}/cancel` | admin+ |
| POST | `/ai-studio/train/{job_id}/resume` | admin+ — ต่อจาก `last.pt` + `results.csv` เมื่อมี checkpoint (`resume_available=true`; รวมงาน `failed` / `cancelled` / `running` ที่ค้าง) |
| POST | `/ai-studio/train/{job_id}/promote` | admin+ — ลงทะเบียน `AIModel` จาก `result_model_path` + สร้างแถว **`model_evaluations`** (`status=completed`) จาก metrics ช่วง val ของงานเทรน (per-class, confusion matrix, scalar mAP/P/R); ใส่ `config.promoted_evaluation_id`, `config.classes` และ `ai_model_versions.class_list` จากคลาสของเวอร์ชันที่เทรน |

**Training progress:** Redis `ai_vision:training_progress:{job_id}`; worker seed ความคืบหน้าจาก `results.csv` ตอน resume; UI อ่าน `progress` จาก DB + polling/WS log

---

## 11. WebSocket (`/api/v1/ws`)

การยืนยันตัวตน: query **`?token=<JWT>`**

| Path | การใช้งาน |
|------|------------|
| `/ws/stream/{pipeline_id}` | สตรีมเฟรมวิดีโอ (ไบนารี) — ตรวจสิทธิ์ pipeline ตามบริษัท; เฉพาะ `role=superadmin` เท่านั้นที่ข้าม company check ได้ |
| `/ws/camera-preview/{session_id}` | พรีวิวกล้อง (ไบนารี JPEG ต่อเนื่อง) — ตรวจ meta ใน Redis ตาม `company_id` ใน JWT; superadmin อนุญาตเมื่อ session ยังมี meta |
| `/ws/browser-ingest/{feed_id}` | **ส่ง** JPEG จากเบราว์เซอร์เข้าคิว Redis (`ai_vision:browser_ingest:{feed_id}`) — รับเฉพาะ **binary**; ตรวจ JWT + meta `ai_vision:browser_feed_meta:{feed_id}` (`company_id`, `camera_id`); superadmin ผ่านได้; worker pipeline `protocol=browser` ใช้ `BRPOP` จากคิวนี้ |
| `/ws/events` | อีเวนต์ JSON แบบเรียลไทม์ — subscribe ช่อง Redis เดียวกับ worker; payload รวมทั้ง **อีเวนต์ detection** และข้อความสถานะ pipeline (`event_type` ขึ้นต้น `PIPELINE_`) — ฝั่ง **`TenantLayoutComponent`** กรอง `PIPELINE_*` ออกจาก toast |

**คำนำหน้าเต็ม:** ตารางด้านบนเป็น path **ต่อท้าย** `/api/v1/ws` เช่น สตรีม pipeline = **`/api/v1/ws/stream/{pipeline_id}`** (ตรงกับ `environment.wsUrl` + `/stream/...` ใน frontend)

**หมายเหตุ:** การยืนยันตัวตนของ `/ws/events` ใช้ **`?token=<JWT>` เท่านั้น** (ไม่ส่ง `pipeline_id` ใน URL) — ฝั่ง Angular **`WebSocketService.connectEvents()`** เปิดสาย **`/events` เดียว** แล้วกรอง `pipeline_id` ที่ client; **`AuthService.logout()`** เรียก **`resetSharedEventsConnection()`** เพื่อปิดสายร่วม

**หมายเหตุ:** `connectStream` ใน Angular มี auto-retry; **`connectCameraPreview`** ไม่ retry (กันยิง worker เมื่อ URL ผิด). หน้า ingest กล้องเบราว์เซอร์ใช้ **`WebSocket` แบบตรง** (ไม่ผ่าน `WebSocketService` retry) — ดู `BrowserCameraIngestComponent`

---

## 12. รากแอป (ไม่มี `/api/v1`)

| Method | Path |
|--------|------|
| GET | `/health` |
| GET | `/health/detailed` |
| GET | `/metrics` | สำหรับ Prometheus |
| (static) | `/floor-plans/*` | ไฟล์แผนชั้นที่อัปโหลดผ่าน `POST /locations/{id}/floor-plan` — mount จาก `FLOOR_PLAN_DIR` (ค่าเริ่มต้น `/app/floor_plans`) |
| (static) | `/playground/*` | รูปผล **AI Studio Playground** (annotate) — volume **`playground`**; โฟลเดอร์ **`pending/`** ใช้ส่งงานระหว่าง API กับ worker (ไม่ควรเปิดสาธารณะโดยไม่มี auth ที่หน้า UI — ลิงก์มักโหลดหลังล็อกอิน) |

---

## 13. API Keys (`/api/v1/api-keys`)

| Method | Path | สิทธิ์ | คำอธิบาย |
|--------|------|--------|-----------|
| POST | `/api-keys` | company_admin+ | สร้าง API key (raw key จะแสดง**ครั้งเดียว**) — rate limit 10/min |
| GET | `/api-keys` | company_admin+ | รายการ API key ของบริษัท (ต้องมี `company_id` บนบัญชี; superadmin ไม่มี tenant ใช้ไม่ได้) |
| DELETE | `/api-keys/{key_id}` | company_admin+ | ยกเลิก/revoke API key |

**หน้า UI:** แท็บ **API Keys** ใน **`/app/settings`** — เรียก endpoint ด้านบน; ใช้ได้เมื่อผู้ใช้มี `company_id` (เช่น `company_admin` หรือ `superadmin` ที่ผูกบริษัท)

---

## 13b. Enterprise governance (`/api/v1/enterprise`)

Prefix รวม RBAC, export, SSO, saved views, worker nodes — ส่วนใหญ่ต้อง **`settings:write`** หรือ **`users:read|write`** เมื่อ **`ENABLE_RBAC_AUTH=1`** (default)

### RBAC

| Method | Path | สิทธิ์ | คำอธิบาย |
|--------|------|--------|-----------|
| GET | `/enterprise/rbac/me` | ล็อกอินแล้ว | สิทธิ์ปัจจุบัน + `roles[]` + `rbac_strict` |
| GET | `/enterprise/rbac/roles` | `settings:write` | รายการ system + custom roles ของ tenant |
| GET | `/enterprise/rbac/permissions` | `settings:write` | catalog permission สำหรับสร้าง custom role |
| POST | `/enterprise/rbac/roles` | `settings:write` | สร้าง custom role (`code`, `name`, `permissions[]`) |
| PUT | `/enterprise/rbac/roles/{role_id}` | `settings:write` | แก้ custom role (system role แก้ไม่ได้) |
| DELETE | `/enterprise/rbac/roles/{role_id}` | `settings:write` | ลบ custom role (ต้องไม่มี user ค้าง) |
| GET | `/enterprise/rbac/users/{user_id}/assignment` | `users:read` | role ที่ assign อยู่ |
| PUT | `/enterprise/rbac/users/{user_id}/assignment` | `users:write` | เปลี่ยน role (`role_id`) — invalidate user cache |

**Permission strings (catalog):** `cameras:read|write`, `pipelines:read|write`, `events:read|write`, `users:read|write`, `settings:read|write`, `models:read|write`, `ai_studio:read|write` — custom role ใช้ได้เฉพาะรายการนี้ (ไม่มี `*`)

**หมายเหตุ:** JWT มี claim **`role`** (legacy), **`assigned_role_code`**, **`permissions[]`** (snapshot ตอน login) — authorization ฝั่ง API ยังอ่าน **`user_role_assignments`** + **`role_permissions`** จาก DB; เปลี่ยน role ต้อง login ใหม่หรือเรียก **`GET /enterprise/rbac/me`** เพื่อ refresh UI

### Export / SSO / Saved views / Worker nodes

| Method | Path | สิทธิ์ | คำอธิบาย |
|--------|------|--------|-----------|
| GET/POST | `/enterprise/export-jobs` | `settings:write` | คิว GDPR export (`ENABLE_DATA_EXPORT_WORKER`) |
| GET | `/enterprise/export-jobs/{job_id}` | `settings:write` | สถานะ + download path |
| GET/POST/DELETE | `/enterprise/saved-views` | `events:read` / `pipelines:read` / `cameras:read` (ตาม `page_key`; shared ต้อง `:write` คู่กัน) | preset ตัวกรอง — UI บน Events, Pipelines, Cameras |
| GET | `/enterprise/worker-nodes` | `settings:write` | fleet registry sync Redis |
| GET/POST | `/enterprise/sso-providers` | `settings:write` | OIDC/SAML config (`ENABLE_SSO_LOGIN`) |
| GET | `/enterprise/integrations/templates` | `integrations:read` หรือ `settings:read` | เทมเพลต webhook: attendance, gate_open, blacklist, people_count, box_count — ต้องลงทะเบียนก่อน `/integrations/{id}` |
| GET/POST/PATCH/DELETE | `/enterprise/integrations` | `integrations:read` / `integrations:write` | ปลายทางส่งออก; `event_filter` รับ `identity` (`known`/`unknown`), `person_ids`, `min_box_count`; canonical มี `facts` สำหรับแมป |

**หน้า UI:** Settings → แท็บ **Enterprise** (`EnterpriseAdminPanelComponent`, `RbacRoleDialogComponent`); Events → dropdown saved views

---

## 14. Feature Flags (`/api/v1/superadmin/feature-flags`)

สิทธิ์: **superadmin** เท่านั้น

| Method | Path | คำอธิบาย |
|--------|------|-----------|
| GET | `/superadmin/feature-flags` | คืนค่าเป็น object ชื่อ flag → boolean (สถานะ in-memory; ค่าเริ่มต้นจาก env ตอนบูต API) |
| PUT | `/superadmin/feature-flags/{flag_name}` | เปิด/ปิด — body: `{"enabled": true}` หรือ `false` |

**ชื่อ flag ที่รองรับ:** `ENABLE_FACE_RECOGNITION`, `ENABLE_AI_STUDIO`, `ENABLE_VIDEO_ANALYTICS`, `ENABLE_LINE_NOTIFY`, `ENABLE_WEBHOOK`, `ENABLE_TRAINING` — นิยามใน `app/services/feature_flags.py`; ผูก endpoint ด้วย `require_flag` ได้ (ดู §17)

**หน้า UI:** `/superadmin/feature-flags`

---

## 15. Dashboard Analytics (`/api/v1/dashboard`)

| Method | Path | คำอธิบาย |
|--------|------|-----------|
| GET | `/dashboard/summary` | สรุปรวม: total events, pending, active cameras, running pipelines; รองรับ query ตัวกรองเดียวกับ Analytics |
| GET | `/dashboard/aggregates` | **รวมสรุป Analytics ในคำขอเดียว** — query: `days`, `type_days` (ช่วงสำหรับกราฟแยกตามประเภท; ค่าเริ่มต้นเท่า `days` ถ้าไม่ส่ง), `start_date`, `end_date`, `pipeline_id`, `camera_id`, **`heatmap_timezone`** (IANA เช่น `Asia/Bangkok` — heatmap วัน×ชั่วโมงใช้ `timezone()` บน PostgreSQL; SQLite เทสใช้เวลาเก็บโดยตรง); ผลรวมฟิลด์ **`events_heatmap_timezone`**, **`events_by_dow_hour`**, **`hourly_distribution`**, **`top_cameras`**, **`top_pipelines`**, **`detections_by_label`** (นับ label จาก `payload.detections[]` ทุกโมเดล, limit 20); แคช Redis คีย์ prefix **`ai_vision:dashboard_agg:`** (รวมพารามิเตอร์ข้างต้น) + TTL **`DASHBOARD_AGGREGATES_CACHE_TTL_SECONDS`** (ดู [ตัวแปรสภาพแวดล้อม-Redis-และ-Worker.md](./ตัวแปรสภาพแวดล้อม-Redis-และ-Worker.md)) |
| GET | `/dashboard/events-by-day` | จำนวน event ต่อวัน (query: `days=7`, `start_date`, `end_date`, `pipeline_id`, `camera_id`) — ยังมีและ delegate ไป `dashboard_service` |
| GET | `/dashboard/events-by-type` | แยกตาม event_type (query: `days=30`, `start_date`, `end_date`, `pipeline_id`, `camera_id`) |
| GET | `/dashboard/events-by-status` | แยกตาม status (pending/handled/dismissed); รองรับตัวกรองวันที่และตัวตน (pipeline/camera) |


---

## 16. Audit Logs (`/api/v1/superadmin/audit-logs`)

สิทธิ์: **superadmin** เท่านั้น

| Method | Path | คำอธิบาย |
|--------|------|-----------|
| GET | `/superadmin/audit-logs` | Query ที่รองรับ: `company_id`, `user_id`, `action`, `resource_type`, `skip`, `limit` (ค่าเริ่มต้น skip=0, limit≤200) |

**Response:** `AuditLogListResponse` — `{ "items": [...], "total": n }` โดยแต่ละรายการเป็น `AuditLogResponse` จาก `app/schemas/audit_log_schema.py` (ฟิลด์เช่น `id`, `action`, `resource_type`, `resource_id`, `company_id`, `user_id`, `detail`, `created_at`)

**หน้า UI:** `/superadmin/audit-logs` (ตาราง + ตัวกรอง + pagination)

---

## 17. หมายเหตุสำหรับผู้พัฒนา

- ค่า **`FeatureFlag`** ใน `feature_flags.py` สามารถนำไปผูก endpoint ด้วย `require_flag` — สถานะการใช้งานจริงดูที่แต่ละ router (รายการชื่อ flag ดู **§14**)

เอกสารที่เกี่ยวข้อง: [สถาปัตยกรรมระบบ.md](./สถาปัตยกรรมระบบ.md) · [ฐานข้อมูลและโมเดลข้อมูล.md](./ฐานข้อมูลและโมเดลข้อมูล.md) · [กล้อง-พรีวิวและ-URL-สตรีม.md](./กล้อง-พรีวิวและ-URL-สตรีม.md)
