# พัฒนาต่อและเทรนให้มีประสิทธิภาพมากขึ้น

**สถานะล่าสุด:** Copy `ppe_detection_gpu_optimized3/weights/best.pt` → `models/ppe_detection.pt` แล้ว (mAP50-95 ~0.285, 10 epochs)

---

## สิ่งที่ทำแล้ว (พัฒนาต่อโฟกัส preprocessing, temporal filter, bbox smoothing, log)

- **Backend (ai_models_service.py)**  
  - **Preprocessing:** `_preprocess_image_for_ppe()` – CLAHE เมื่อแสงน้อย, denoise + sharpen เมื่อภาพเบลอ (ใช้ IMAGE_BLUR_THRESHOLD, IMAGE_BRIGHTNESS_MIN)  
  - **Temporal filter:** เก็บ N เฟรมล่าสุดต่อ camera; แจ้ง violation เฉพาะเมื่อ type เดียวกันเกิดซ้ำ ≥ K ครั้ง (PPE_TEMPORAL_FILTER_WINDOW=5, PPE_TEMPORAL_FILTER_VOTES=3)  
  - **Violation log:** บันทึก violations ที่ผ่าน temporal filter ลง `logs/ppe_violations.jsonl` (camera_id, timestamp, type, message, detection)  
- **Settings / env:** PPE_PREPROCESSING_ENABLED, PPE_TEMPORAL_FILTER_WINDOW, PPE_TEMPORAL_FILTER_VOTES, PPE_VIOLATION_LOG_ENABLED (ดู env.example)  
- **Frontend (ppe-detection.component.ts):** Bbox smoothing – EMA ของ bbox ต่อ key (helmet_i, vest_i, det_i) เพื่อให้กรอบไม่กระตุก/กระพริบ

---

## ส่วนที่ 1: พัฒนาอะไรต่อ (นอกจากการเทรน)

### 1.1 Backend – การตรวจจับ

| ลำดับ | สิ่งที่ทำ | ผลที่ได้ |
|-------|-----------|----------|
| 1 | **Image preprocessing ก่อนส่งเข้า model** – CLAHE, denoise, sharpen (เฉพาะเมื่อแสงน้อย/เบลอ) | ความแม่นยำในสภาพแสงแย่ดีขึ้น |
| 2 | **ROI / two-stage** – detect person ก่อน แล้ว crop ไป detect PPE ในบริเวณคน (หรือใช้ confidence threshold แยก stage) | ลด false positive, โฟกัสบริเวณที่สนใจ |
| 3 | **Temporal filtering** – เฉลี่ยหรือ vote ผลหลายเฟรม (เช่น 3–5 เฟรม) ก่อนแจ้ง violation | ลดการกระพริบ/แจ้งเตือนผิดชั่วคราว |
| 4 | **ปรับ confidence threshold ต่อ class** – ใช้ `PPE_DETECTION_CONFIDENCE_THRESHOLD` ใน .env ลอง 0.5–0.65 ตามผลจริง | ลด false positive โดยไม่เสีย recall มากเกินไป |

### 1.2 Frontend

| ลำดับ | สิ่งที่ทำ | ผลที่ได้ |
|-------|-----------|----------|
| 1 | **Bbox smoothing** – ทำให้กรอบไม่กระตุก/กระพริบ (เฉลี่ยกับเฟรมก่อน) | UX ดีขึ้น |
| 2 | **Adaptive detection interval** – ปรับช่วงส่งเฟรมตามความเร็วของ backend | ลด queue / ไม่ overload |
| 3 | **Frame skip ที่เหมาะสม** – เช่น process ทุก 2–3 เฟรม ถ้าความเร็วยังไม่พอ | ลด latency / CPU |

### 1.3 ระบบและข้อมูล

- **เก็บ log การแจ้งเตือน / violation** – ใช้วิเคราะห์ว่า class ไหนผิดบ่อย (helmet / vest) เพื่อไปเพิ่มข้อมูลเทรนหรือปรับ threshold
- **A/B เปรียบเทียบ model** – ถ้ามี endpoint หลาย model เปรียบเทียบ best.pt ตัวใหม่กับตัวเก่าในสภาพจริง

---

## ส่วนที่ 2: เทรนยังไงให้มีประสิทธิภาพมากขึ้น

### 2.1 เป้าหมายที่สมเหตุสมผล

- **ตอนนี้:** best.pt จาก gpu_optimized3 ≈ 10 epochs, mAP50-95 ~0.285, imgsz 640
- **เป้า:** ให้ mAP50-95 สูงขึ้น (เช่น 0.35+ เหมือน gpu_optimized4 ที่ 300 epochs) โดยไม่เสียความเร็วมากเกินไป

### 2.2 แนวทางเทรน (เรียงตามผลลัพธ์ที่คาดได้)

#### A. เพิ่ม epochs (ทำได้ทันที)

- โมเดลปัจจุบันเทรนแค่ 10 epochs; gpu_optimized4 ที่ 300 epochs ได้ mAP50-95 ~0.35
- **แนะนำ:** เทรนต่อด้วย **resume** จาก checkpoint ที่มี last.pt  
  - ถ้าใช้โครงเดียวกับ gpu_optimized3: ให้ last.pt อยู่ที่ path ที่ script อ่านได้ แล้วรัน:
  ```bash
  cd IVAP_SERVICE
  .venv\Scripts\activate
  python scripts/train_ppe_model.py --resume
  ```
  - หรือตั้ง **PPE_TRAINING_EPOCHS=50 หรือ 100** ใน .env แล้วเทรนใหม่จาก `models/ppe_detection.pt` (copy best.pt ไปเป็นจุดเริ่มต้น)
- **ผลที่คาดได้:** mAP50-95 สูงขึ้นชัดเจนเมื่อเทรนครบ 50–100+ epochs

#### B. ปรับ .env สำหรับเทรนรอบใหม่

| ตัวแปร | ค่าปัจจุบัน (ตัวอย่าง) | แนะนำสำหรับ “ประสิทธิภาพสูงสุด” |
|--------|-------------------------|----------------------------------|
| PPE_MODEL_SIZE | n | n หรือ s (s แม่นขึ้นแต่ช้าขึ้นเล็กน้อย) |
| PPE_TRAINING_EPOCHS | 50 | **80–150** (หรือมากกว่า ถ้ามีเวลา) |
| PPE_TRAINING_IMG_SIZE | 1280 | **640** ถ้า GPU memory น้อย; **1280** ถ้า VRAM พอ (แม่นขึ้น) |
| PPE_TRAINING_BATCH_SIZE | 16 | **8–16** ตาม VRAM (ลดถ้า OOM) |
| PPE_TRAINING_DEVICE | cuda | **cuda** |

#### C. Dataset

- **จำนวนภาพ:** ยิ่งมากและหลากหลาย (มุม, แสง, หมวก/เสื้อหลายแบบ) ยิ่งดี
- **ความสมดุล class** – ให้จำนวนภาพของ helmet / no_helmet / safety_vest / no_safety_vest ไม่ต่างกันมากเกินไป
- **คุณภาพ label** – ตรวจว่ากรอบครอบวัตถุพอดี ไม่ขาด ไม่เลื่อน

#### D. Augmentation (ใน YOLO มีอยู่แล้ว)

- ใน script เทรนใช้ค่า default ของ Ultralytics ได้ (mosaic, mixup, fliplr ฯลฯ)
- ถ้าภาพในงานจริงมี **มุมเอียง / สีแปลก** ค่อยเพิ่ม augmentation เฉพาะทางใน dataset หรือใน config เทรน

### 2.3 ลำดับการทำแนะนำ

1. **ระยะสั้น:**  
   - ใช้โมเดลที่ copy แล้ว (`models/ppe_detection.pt`) ในระบบจริง  
   - ปรับ **PPE_DETECTION_CONFIDENCE_THRESHOLD** ใน .env (ลอง 0.55–0.65)  
   - ทำ **temporal filtering / Bbox smoothing** ตามส่วนที่ 1  

2. **เทรนรอบถัดไป:**  
   - ตั้ง **PPE_TRAINING_EPOCHS=80 หรือ 100**  
   - เลือก **imgsz=640 หรือ 1280** ตาม GPU  
   - เทรนจาก **yolov8n.pt** (เทรนใหม่) หรือจาก **models/ppe_detection.pt** (ถ้า script รองรับการโหลดจาก path นี้)  
   - หลังเทรนจบ **เก็บโฟลเดอร์ weights/** ให้ครบ แล้วค่อย copy **best.pt** → `models/ppe_detection.pt`  

3. **ระยะกลาง:**  
   - เพิ่มข้อมูลเทรนและปรับความสมดุล class  
   - ลอง **model size s** ถ้าต้องการความแม่นยำมากขึ้นและรับความช้าได้เล็กน้อย  
   - พัฒนา **ROI / two-stage** และ **image preprocessing** ตามส่วนที่ 1  

---

## สรุปสั้นๆ

- **พัฒนาต่อ:** โฟกัสที่ preprocessing, ROI/two-stage, temporal filtering, Bbox smoothing และปรับ confidence threshold; พร้อมเก็บ log เพื่อใช้ปรับ dataset/เทรนรอบถัดไป  
- **เทรนให้มีประสิทธิภาพมากขึ้น:** เพิ่ม epochs (80–150+), ใช้ imgsz 1280 ถ้า GPU พอ, เติมและสมดุล dataset แล้วค่อยลอง model ขนาด s ถ้าต้องการความแม่นยำสูงขึ้น

ถ้าต้องการให้ช่วยเขียน patch สำหรับ script เทรน (เช่น อ่านเริ่มต้นจาก `models/ppe_detection.pt` หรือเพิ่ม argument สำหรับ epochs/imgsz) บอกได้เลยว่าจะให้รองรับแบบไหน
