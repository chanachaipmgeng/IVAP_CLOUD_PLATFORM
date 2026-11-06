# คู่มือการตั้งค่า .env.prod (Production)

อธิบายตัวแปรใน `settings.py` และค่าที่แนะนำสำหรับ Production

---

## Database & Redis

| ตัวแปร | คำอธิบาย | ค่าแนะนำ Production |
|--------|----------|---------------------|
| `DATABASE_URL` | Connection string (มัก build จาก DB_HOST, DB_USER, DB_PASSWORD, DB_NAME) | `postgresql+asyncpg://user:pass@db:5432/ivap_prod` |
| `REDIS_URL` | Redis สำหรับ cache/session | `redis://redis:6379/0` (ถ้าใช้ Docker stack) |

---

## JWT & Security

| ตัวแปร | คำอธิบาย | ค่าแนะนำ Production |
|--------|----------|---------------------|
| `SECRET_KEY` | รหัสลับสำหรับ JWT — **ต้องเปลี่ยน** | สร้างค่าสุ่มยาว (เช่น `openssl rand -hex 32`) |
| `JWT_ALGORITHM` | อัลกอริทึม JWT | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | อายุ token (นาที) | `1440` (24 ชม.) หรือน้อยลงถ้าต้องการความปลอดภัยสูง |

---

## Face Recognition (InsightFace / ArcFace)

| ตัวแปร | คำอธิบาย | ค่าแนะนำ Production |
|--------|----------|---------------------|
| `FACE_RECOGNITION_THRESHOLD` | **เกณฑ์ความเหมือนขั้นต่ำ (Cosine Similarity 0–1)** ถ้า similarity ≥ ค่านี้ถือว่า match | **0.5–0.6** (0.5 ผ่อนปรน, 0.6 สมดุล, 0.4 หลวมเกิน) |
| `FACE_DETECTOR_MODEL` | Engine ตรวจจับใบหน้า | **insightface** (โปรเจกต์ใช้ InsightFace; ค่า `cnn` ไม่ตรงกับ code ปัจจุบัน) |

หมายเหตุ: ใน `settings.py` default เป็น 1.24 แต่ใน code ใช้เป็น **similarity** (สูงสุด 1.0) ดังนั้นใน .env ควรใช้ 0.5 หรือ 0.6

---

## Image Quality (ก่อนส่งเข้า AI)

| ตัวแปร | คำอธิบาย | ค่าแนะนำ Production |
|--------|----------|---------------------|
| `IMAGE_BLUR_THRESHOLD` | เกณฑ์ Laplacian variance — ต่ำกว่า = ถือว่าเบลอ จะทำ sharpen | `0.3` (ตาม default) หรือปรับตามภาพจริง |
| `IMAGE_BRIGHTNESS_MIN` | ความสว่างขั้นต่ำ (ใช้ CLAHE ถ้าต่ำกว่า) | `50` |
| `IMAGE_BRIGHTNESS_MAX` | ความสว่างสูงสุด | `200` |

---

## Storage (Docker Production)

| ตัวแปร | คำอธิบาย | ค่าแนะนำ Production |
|--------|----------|---------------------|
| `UPLOAD_DIR` | โฟลเดอร์อัปโหลดไฟล์ | `/app/data/uploads` (ให้ mount volume) |
| `ENROLLED_DIR` | โฟลเดอร์รูปที่ลงทะเบียนใบหน้า | `/app/data/enrolled` |

---

## Verification Settings

| ตัวแปร | คำอธิบาย | ค่าแนะนำ Production |
|--------|----------|---------------------|
| `VERIFICATION_TIMEOUT` | Timeout การยืนยันตัวตน (วินาที) | `30` |
| `VERIFICATION_MAX_ATTEMPTS` | จำนวนครั้งที่ลองได้ต่อ session | `3` |
| `FACE_QUALITY_THRESHOLD` | เกณฑ์คุณภาพรูปใบหน้า (0–1) ต่ำกว่านี้ไม่ยอมรับ | `0.7` |
| `FINGERPRINT_QUALITY_THRESHOLD` | เกณฑ์คุณภาพลายนิ้วมือ | `0.8` |

---

## PPE Detection (Safety)

| ตัวแปร | คำอธิบาย | ค่าแนะนำ Production |
|--------|----------|---------------------|
| `PPE_DETECTION_CONFIDENCE_THRESHOLD` | Confidence ขั้นต่ำของ model (ต่ำ = จับได้มากขึ้นแต่ false positive มากขึ้น) | **0.45–0.55** (0.3 ต่ำมาก) |
| `PPE_PREPROCESSING_ENABLED` | เปิด CLAHE/sharpen เมื่อแสงน้อยหรือเบลอ | `true` |
| `PPE_TEMPORAL_FILTER_WINDOW` | จำนวนเฟรมล่าสุดที่เก็บ | `5` |
| `PPE_TEMPORAL_FILTER_VOTES` | ต้องเกิด violation ซ้ำกี่ครั้งใน window ถึงแจ้ง (ลด false alarm) | `2` หรือ `3` |
| `PPE_VIOLATION_LOG_ENABLED` | บันทึก log violation | `true` |

---

## CORS

| ตัวแปร | คำอธิบาย | ค่าแนะนำ Production |
|--------|----------|---------------------|
| `CORS_ORIGINS` | Domain ที่อนุญาต (คั่นด้วย comma) | ใส่เฉพาะ domain จริง เช่น `https://yourdomain.com,https://app.yourdomain.com` |

---

## Performance & Startup

| ตัวแปร | คำอธิบาย | ค่าแนะนำ Production |
|--------|----------|---------------------|
| `EAGER_LOAD_AI_MODELS` | โหลด AI models ตอน startup | `false` (startup เร็ว, โหลดเมื่อใช้ครั้งแรก) |
| `AUTO_CREATE_TABLES` | สร้างตารางอัตโนมัติ | **false** (production ใช้ migration เช่น Alembic) |

---

## AI Microservice (Remote Inference)

| ตัวแปร | คำอธิบาย | ค่าแนะนำ Production |
|--------|----------|---------------------|
| `AI_SERVICE_URL` | Base URL ของ IVAP_AI_SERVICE (ไม่มี trailing slash) | `http://ai_engine:5000` (ใน Docker stack) |
| `AI_SERVICE_API_KEY` | API key สำหรับเรียก AI Service (ส่งเป็น `X-AI-Service-Key` header) | สร้างค่าสุ่ม (เช่น `openssl rand -hex 16`) |
| `REMOTE_SMOKE_INFERENCE` | Offload smoke/fire detection ไป AI microservice | `true` (เมื่อ `AI_SERVICE_URL` ตั้งค่าแล้ว) |
| `REMOTE_FACE_INFERENCE` | Offload face embedding ไป AI microservice | `false` (เปิดเมื่อต้องการแยก GPU) |
| `REMOTE_PPE_INFERENCE` | Offload PPE detection ไป AI microservice | `false` (เปิดเมื่อต้องการแยก GPU) |

---

## สรุปค่าที่ควรแก้ใน .env.prod

1. **SECRET_KEY** – เปลี่ยนเป็นค่าสุ่มแข็งแรง
2. **FACE_RECOGNITION_THRESHOLD** – ใช้ **0.5** หรือ **0.6** (ไม่ใช้ 0.4 หรือ 1.24)
3. **FACE_DETECTOR_MODEL** – ใช้ **insightface**
4. **UPLOAD_DIR / ENROLLED_DIR** – ใช้ `/app/data/uploads` และ `/app/data/enrolled` ถ้า run ใน Docker
5. **PPE_DETECTION_CONFIDENCE_THRESHOLD** – ใช้ **0.5** (หรือ 0.45–0.55)
6. **AUTO_CREATE_TABLES** – ใช้ **false** ใน production
7. **CORS_ORIGINS** – ใส่เฉพาะ domain จริง
8. **REDIS_URL** – ใช้ `redis://redis:6379/0` ถ้า Redis อยู่ใน Docker เดียวกับ app
