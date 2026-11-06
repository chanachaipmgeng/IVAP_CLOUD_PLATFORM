# แคตตาล็อกฟีเจอร์วิดีโอ → การผสม IVAP

เอกสารนี้ดำเนินการตามแผน “ก่อนนำรายการฟีเจอร์ (รายการยาวระดับผลิตภัณฑ์) เข้าระบบ IVAP” เมื่อยัง**ไม่มีไฟล์น้ำหนักโมเดล** — ใช้เป็นแม่แบบ triage, สัญญา API, แผนข้อมูล, ขั้นตอน integrate และ ops

---

## 1. คัดกรองและ Phase 1 (triage)

### 1.1 ชั้นเทคนิค (taxonomy)

| กลุ่ม | คำอธิบาย | ความเหมาะกับ IVAP ปัจจุบัน (YOLO + `detect_objects`) | หมายเหตุ |
|--------|-----------|------------------------------------------------------|-----------|
| **A — Single-frame detection** | ตรวจวัตถุ/คลาสในภาพหนึ่งเฟรม | สูง — เพิ่ม `model_configs` + `.pt` | ต้องกำหนดชื่อคลาสให้ตรงกับโค้ดแมป |
| **B — Temporal / behaviour** | อาศัยหลายเฟรม: loitering, หลับในเวร, ขาดตำแหน่ง | ต่ำโดยตรง — ต้อง tracker + state + กฎเวลา | ใช้ DeepSORT/สถานะกล้องที่มีบางส่วน + logic เพิ่ม |
| **C — OCR / ข้อความ / LPR** | ทะเบียน, ป้าย, ชื่อเรือ | แยก pipeline (ไม่ใช่แค่ YOLO เดียว) | พิจารณา microservice หรือบริการ OCR |
| **D — โดเมนพิเศษ** | เหมือง, สายพาน, เรือ, ฯลฯ | ต้องข้อมูลฉากจริง + fine-tune | ไม่ควรเริ่มก่อนมี dataset โดเมน |

### 1.2 การจัดกลุ่มตัวอย่างจากแคตตาล็อกยาว (อ้างอิงชื่อฟีเจอร์ทั่วไป)

- **กลุ่ม A:** Fire Alarm, Smoke Alarm, Safety Helmet…, Reflective Vest…, Smoking, Fall Detection, No Mask, Illegal Parking (ถ้าเป็น detect ยาน/คน), Exposed Skin, Weapon Detection, Gas Cylinder Detection, ฯลฯ  
- **กลุ่ม B:** Loitering, Personnel Sleeping on Duty, Personnel Absence from Post, Crowd Gathering (ถ้านิยามเป็นพฤติกรรมต่อเวลา), Prolonged Mobile Phone Usage  
- **กลุ่ม C:** License Plate Recognition, General Scene Text Recognition, Ship Name Recognition, Power Grid Nameplate Recognition  
- **กลุ่ม D:** Mining / Conveyor / Ship / Charging station ชุดยาว — ผูกกับสถานที่และกล้องจริง

### 1.3 Phase 1 ที่แนะนำ (3–5 รายการ — สอดคล้อง IVAP ที่มีอยู่)

ลำดับนี้ใช้ “ของพร้อมใน repo” ก่อน แล้วค่อยขยายเมื่อมีข้อมูล + weight

| ลำดับ | ฟีเจอร์ (ธุรกิจ) | โมเดล/เส้นทางใน IVAP | กลุ่ม |
|-------|-------------------|------------------------|--------|
| 1 | Fire / Smoke | `smoke_detection` + `POST .../hazards/detect` / `detect_environmental_hazards` | A |
| 2 | Helmet / Safety vest (PPE) | `ppe_detection` + `POST .../ppe/detect` | A |
| 3 | Fall | `fall_detection` ใน `model_configs` (ต้องมี `fall_detection.pt` คุณภาพสอดคล้องฉาก) | A |
| 4 | Smoking (ในกรอบ) | `smoking_detection` + `POST .../smoking/detect` + `detect_smoking_violations`; ต้องมี `models/smoking_detection.pt` (หรือ Mock ตอนพัฒนา) | A |
| 5 | Mobile phone usage | **Phase 2** หรือ 1b หลังมี dataset — โครงเดียวกับข้อ 4 | A |

**ไม่ใส่ใน Phase 1:** Loitering, absence from post, sleeping on duty (กลุ่ม B) จนกว่าจะมีกฎเวลา + tracking ชัดเจน — OCR/LPR (กลุ่ม C) และโดเมนเหมือง/เรือ (กลุ่ม D) หลังมีข้อมูลเฉพาะทาง

---

## 2. สัญญาผลลัพธ์และแมป API (define-contract)

### 2.1 ฟิลด์ขั้นต่ำต่อการตรวจจับ (detection / hazard / violation)

- `bbox`: `[x1, y1, x2, y2]` ในระบบพิกัดของภาพที่ส่งเข้าโมเดล  
- `class_name`, `confidence`  
- `camera_id`, timestamp (ฝั่งเซิร์ฟเวอร์)  
- (ถ้ามี) `track_id` เมื่อใช้ tracker

### 2.2 แมปกับสคีมาที่มี

อ้างอิง [`IVAP_SERVICE/src/schemas/video_analytics_schema.py`](../IVAP_SERVICE/src/schemas/video_analytics_schema.py):

| ประเภทผล | ใช้เมื่อ | ฟิลด์หลัก |
|-----------|----------|-----------|
| `DetectionResponse.detections` | วัตถุทั่วไปจาก `POST .../models/{id}/detect` | รายการ dict bbox + class |
| `DetectionResponse.hazards` | ควัน/ไฟ / environmental | `type`, `severity`, `message`, `detection` |
| `DetectionResponse.violations` | safety ร่วมกับบาง model | ใกล้เคียง PPE pipeline |
| `PPEDetectionResponse` | เฉพาะ PPE | compliance, locations, ฯลฯ |

**แนวทางตั้งชื่อ `hazard.type` / violation type:** ใช้ snake_case คงที่ เช่น `smoke_detection`, `fire_detection`, `fall_detection`, `smoking_detection` — หลีกเลี่ยงการแตกสาขาเป็นชื่อยาวภาษาอังกฤษจาก vendor ใน JSON (เก็บไว้ใน `message` หรือ metadata ถ้าจำเป็น)

### 2.3 ตัวอย่างกฎแจ้งเตือน (template)

| ฟีเจอร์ | เงื่อนไขขั้นต่ำ (ตัวอย่าง) | หมายเหตุ |
|---------|----------------------------|-----------|
| Fire/Smoke | confidence ≥ threshold (env `SMOKE_FIRE_CONFIDENCE_THRESHOLD`) + อาศัย temporal filter ใน UI/บริการถ้าต้องการลด false positive | มี path WS ingest |
| PPE | ตาม `PPE_TEMPORAL_FILTER_*` ใน settings | ลดสั่น |
| Fall | ต้องกำหนด: ต้องเห็น class `falling` ติดกัน N เฟรมหรือไม่ | แนะนำเพิ่มหลังมีข้อมูล |
| Smoking (YOLO) | confidence ≥ `SMOKING_DETECTION_CONFIDENCE_THRESHOLD` + แนะนำหลายเฟรมใน UI | แยกจาก smoke/fire สิ่งแวดล้อม |
| Smoking (pose heuristic) | เมื่อ `ENABLE_SMOKING_YOLO_IN_PROCESS_FRAME=false` ใน process-frame | ไม่แทนโมเดลเฉพาะทาง |
| Phone (อนาคต) | แนะนำอย่างน้อย 2–3 เฟรมติดก่อน alert | กลุ่ม B เบา |

---

## 3. แผนข้อมูล (data-plan)

### 3.1 แนวทำต่อ Phase 1 รายการ

| รายการ | คลาสที่ควรนิยาม | ปริมาณภาพ (แนวทางเริ่มต้น) | สภาพแสง/ฉาก | Metric ก่อน production |
|--------|------------------|---------------------------|-------------|-------------------------|
| Fire/Smoke | `smoke`, `fire` (+ alias ในโค้ด) | หลายร้อยต่อคลาสขึ้นไป + hard negative | ในร่ม/กลางแจ้ง/กล้องมือถือ | mAP หรือ PR @ fixed IoU + ทดสอบ false alarm บนวิดีโอจริง |
| PPE | ตามโมเดล: helmet, vest, no_helmet, ฯลฯ | ตาม [PPE training guide](../IVAP_SERVICE/docs/guides/PPE_MODEL_TRAINING_GUIDE.md) | สะท้อนแสง, หลังแสง | ความแม่นยำต่อประเภท violation |
| Fall | `falling` vs ท่าอื่น | อย่างน้อยหลายร้อยต่อคลาส | พื้นโรงงาน vs สำนักงาน | recall สูงเป็นหลัก (safety) + ทดสอบท่าใกล้เคียง |
| Smoking (1b) | `smoking`, `not_smoking` หรือวัตถุบุหรี่ | 500+ ต่อคลาส เป็นอย่างน้อย | ระยะกล้องหลากหลาย | precision สูงถ้าใช้ปรับบุคลากร |

### 3.2 ชื่อคลาส

- ให้ตรงกับที่ `ai_models_service` คาดหรือเพิ่มฟังก์ชันแมปแบบ `_canonical_smoke_fire_class` (ควัน/ไฟ) หรือ `_is_smoking_detection_positive` (สูบบุหรี่)  
- บันทึก mapping ใน README ข้างโมเดล (เช่น [`IVAP_SERVICE/models/SMOKE_FIRE_MODEL.txt`](../IVAP_SERVICE/models/SMOKE_FIRE_MODEL.txt), [`IVAP_SERVICE/models/SMOKING_MODEL.txt`](../IVAP_SERVICE/models/SMOKING_MODEL.txt))

---

## 4. เทรนและผสมโค้ด IVAP (train-integrate)

### 4.1 สคริปต์และคู่มือที่มีอยู่

- ควัน/ไฟ: [`IVAP_SERVICE/dataset/smoke_fire/README.txt`](../IVAP_SERVICE/dataset/smoke_fire/README.txt), `scripts/train_smoke_fire_model.py`, `scripts/verify_smoke_fire_model.py`  
- สูบบุหรี่: [`IVAP_SERVICE/dataset/smoking/README.txt`](../IVAP_SERVICE/dataset/smoking/README.txt), `scripts/train_smoking_model.py`, `scripts/verify_smoking_model.py`  
- PPE: `IVAP_SERVICE/docs/guides/PPE_MODEL_TRAINING_GUIDE.md`, `PPE_MODEL_SETUP_GUIDE.md`  
- ทดสอบ API: `IVAP_SERVICE/docs/HOW_TO_TEST.md`, `PPE_DETECTION_TESTING_GUIDE.md`

### 4.2 Checklist หลังได้ไฟล์ `.pt`

1. วางไฟล์ภายใต้ `MODEL_BASE_DIR` (ค่า default คือราก `IVAP_SERVICE`) ตาม path ใน [`model_configs`](../IVAP_SERVICE/src/services/ai_models_service.py)  
2. เพิ่มหรือแก้ entry ใน `model_configs`: `path`, `type`, `classes`, `confidence_threshold`  
3. ถ้าเป็น YOLO มาตรฐาน: ใช้ `POST /api/v1/ai-models/models/{model_id}/detect`  
4. ถ้าเป็น environmental เช่นเดียวกับควัน/ไฟ: ผูกเข้า `detect_environmental_hazards` หรือแยกฟังก์ชันตามรูปแบบ `smoke_detection`  
5. รัน verify script (ถ้ามี) + ทดสอบด้วยภาพ hold-out

### 4.3 Inference หนัก

- ตั้ง `REMOTE_SMOKE_INFERENCE` + `AI_SERVICE_URL` เมื่อต้องการแยก GPU ไป [`IVAP_AI_SERVICE`](../IVAP_AI_SERVICE/README.md) — ขยาย pattern เดียวกันให้โมเดลอื่นได้ภายหลัง

---

## 5. ปฏิบัติการ (ops)

### 5.1 Deploy โมเดล

- Mount โฟลเดอร์โมเดลใน container ตาม [`docs/PRODUCTION_RUNBOOK.md`](PRODUCTION_RUNBOOK.md) และ compose (เช่น `./IVAP_SERVICE/models` → `/app/models` หรือ path ที่โปรเจกต์ใช้)

### 5.2 GPU / ทรัพยากร

- ตรวจ `torch` / CUDA ในล็อกสตาร์ท `AIModelManager`  
- จำกัด concurrent inference: WebSocket `WS_HAZARD_MAX_CONCURRENT`, rate limit `RATE_LIMIT_*`, ยกเว้น prefix สำหรับ `ai-models` ตาม settings

### 5.3 Realtime จากเบราว์เซอร์

- อ่าน [`docs/VIDEO_INGEST_WEBSOCKET_ARCHITECTURE.md`](VIDEO_INGEST_WEBSOCKET_ARCHITECTURE.md) — `hazard_frame`, JWT `WS_REQUIRE_JWT`, throttle `WS_HAZARD_*`

---

## 6. Portal (Angular) — หน้าทดสอบ

หน้า **PPE**, **ควัน/ไฟ**, **สูบบุหรี่** ใน portal ใช้รูปแบบเดียวกันโดยย่อ: `GlassCard`, กล้อง/อัปโหลด, ส่ง `imageData` ไป API ด้วย JWT

- **ดัชนี route, service, endpoint:** [`docs/PORTAL_AI_DETECTION_PAGES.md`](PORTAL_AI_DETECTION_PAGES.md)  
- กฎ Cursor สำหรับแก้โค้ดหมวดนี้: `.cursor/rules/ivap-portal-video-ai.mdc`

---

## สรุปลำดับงานจริง

1. ล็อก **Phase 1** ตามตาราง 1.3  
2. ยืนยัน **สัญญา + กฎ alert** ตามหมวด 2  
3. รวบรวม/เทรนข้อมูลตามหมวด 3  
4. วาง weight + แก้ `model_configs` + ทดสอบ API ตามหมวด 4  
5. ขึ้น production ตามหมวด 5  

เมื่อพร้อมขยาย Phase 2 (temporal, OCR, โดเมนพิเศษ) ให้เปิด epic แยกและออกแบบ state/tracker ก่อนเพิ่มโมเดลล้วนๆ
