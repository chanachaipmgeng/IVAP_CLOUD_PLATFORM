# การตรวจสอบหน้า /portal/ppe-detection กับ API Backend

## สรุปความสอดคล้อง Frontend–Backend

### 1. API Endpoint และ Request/Response

| รายการ | Frontend | Backend | สถานะ |
|--------|----------|---------|--------|
| URL | `POST ${apiUrl}/ai-models/ppe/detect` | `POST /api/v1/ai-models/ppe/detect` | ตรงกัน |
| Request body | `{ image_data, camera_id?, confidence_threshold? }` | `DetectionRequest`: image_data (required), camera_id, confidence_threshold (optional) | ตรงกัน |
| Auth | Interceptor ส่ง `Authorization: Bearer <token>` | `Depends(authenticate_jwt)` | ต้อง login ก่อนเรียก API |
| Response | `PPEDetectionResult`: detections, helmet_locations, safety_vest_locations, compliance_status | `PPEDetectionResponse`: fields เดียวกัน | ตรงกัน |

- **Frontend** ส่งรูปเป็น Base64 (หรือ data URL `data:image/jpeg;base64,...`) ผ่าน `image_data`
- **Backend** decode Base64 → OpenCV image → โหลด model `ppe_detection` → เรียก `detect_ppe()` → คืนค่า detections, helmet_locations, safety_vest_locations, compliance_status

### 2. สาเหตุที่ "ไม่ detect เจอ" และแนวทางแก้

#### สาเหตุหลัก

1. **ไม่มีไฟล์ model `ppe_detection.pt`**
   - Backend ใช้ path: `MODEL_BASE_DIR/models/ppe_detection.pt` (default คือ `./models/ppe_detection.pt`)
   - ถ้าไฟล์ไม่มี → ใช้ **Mock model** (คืนแค่ detection ประเภท "person" 1 กล่อง ไม่มี helmet/safety_vest จริง)
   - **แก้:** copy ไฟล์ weight ที่ train แล้วมาไว้ที่ `IVAP_SERVICE/models/ppe_detection.pt`  
     ตัวอย่าง: `copy runs\detect\<run_name>\weights\best.pt models\ppe_detection.pt` แล้ว restart backend

2. **Confidence threshold สูงเกินไป**
   - ค่าใน `.env`: `PPE_DETECTION_CONFIDENCE_THRESHOLD=0.6` (หรือ default 0.5)
   - ถ้า model ให้ confidence ต่ำกว่า threshold → ไม่มี detection ใน response
   - **แก้:** ลดเป็น `0.4` หรือ `0.45` ใน `.env` หรือส่ง `confidence_threshold` จาก frontend (รองรับแล้ว)

3. **ไม่ได้ login (401)**
   - หน้า PPE detection เรียก API ผ่าน HttpClient ที่มี auth interceptor
   - ถ้าไม่มี token → 401 → ไม่ได้ผลลัพธ์
   - **แก้:** ให้ผู้ใช้ login ก่อนเข้า /portal/ppe-detection

4. **รูปเสียหรือ format ผิด**
   - Backend คืน 400 ถ้า decode base64 หรือ `cv2.imdecode` ได้ภาพไม่ถูกต้อง
   - **แก้:** ตรวจว่า frontend ส่ง `image_data` เป็น base64 หรือ data URL ที่ถูกต้อง

5. **Model ยังไม่เหมาะกับภาพ**
   - ถ้าใช้ model ที่ train กับชุดข้อมูลคน/หมวก/เสื้อต่างจากสภาพจริง (มุมกล้อง, แสง, ระยะ) อาจได้ confidence ต่ำหรือไม่ detect
   - **แก้:** เทรน/ fine-tune กับข้อมูลที่ใกล้เคียงงานจริง และ/หรือ ลด confidence threshold ชั่วคราว

### 3. สิ่งที่แก้ในโค้ดแล้ว

- **Backend**
  - รองรับ `confidence_threshold` จาก request ใน `POST /ppe/detect` และส่งต่อเข้า `detect_ppe()`
  - แก้ duplicate `except` ใน `detect_objects()` ให้คืน `[]` เมื่อ error

- **Frontend**
  - `PPEDetectionRequest` มี `confidence_threshold?` อยู่แล้ว
  - `detectPPEFromVideo(..., options?)` รองรับ `options.confidence_threshold` และส่งไปใน request

### 4. Checklist เพื่อให้ detection ทำงานเต็มประสิทธิภาพ

- [ ] มีไฟล์ `IVAP_SERVICE/models/ppe_detection.pt` (จาก best.pt ที่ train แล้ว)
- [ ] Restart backend หลัง copy model
- [ ] ผู้ใช้ login ก่อนเข้า /portal/ppe-detection
- [ ] ตั้ง `PPE_DETECTION_CONFIDENCE_THRESHOLD` ใน `.env` ให้เหมาะสม (เช่น 0.4–0.5 ถ้าต้องการจับได้มากขึ้น)
- [ ] ตรวจ log backend: มีข้อความโหลด model จาก path ที่ถูก หรือ "using mock" ถ้าไม่มีไฟล์
- [ ] ทดสอบด้วยรูปที่แน่ใจว่ามีคน+หมวก/เสื้อ (หรือตามที่ model train มา)

### 5. การทดสอบ API โดยตรง

```bash
# ต้องมี token จาก login
curl -X POST "http://localhost:8000/api/v1/ai-models/ppe/detect" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"image_data\": \"data:image/jpeg;base64,/9j/...\", \"camera_id\": \"test\", \"confidence_threshold\": 0.4}"
```

ถ้าตอบ 200 และมี `detections`, `helmet_locations`, `safety_vest_locations` ใน response แสดงว่า backend ทำงานได้ และ frontend จะแสดงผลตามข้อมูลเหล่านี้ได้เมื่อส่ง request ในรูปแบบเดียวกัน
