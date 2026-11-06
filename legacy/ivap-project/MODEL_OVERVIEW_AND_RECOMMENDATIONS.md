# สรุป Model ทั้งโปรเจกต์ และแนวทางที่แนะนำ

## สิ่งที่ทำแล้ว (ตามคำแนะนำ)

- **MODEL_BASE_DIR** – เพิ่มใน `settings.py` และ `env.example` (default `"."`) ทุก path ของ .pt จะ resolve จาก base นี้ ไม่พึ่งแค่ cwd
- **_resolve_model_path()** – ใน `ai_models_service.py` ใช้ `Path(settings.MODEL_BASE_DIR) / path` แล้วโหลดจาก path ที่ resolve แล้วถ้ามีไฟล์
- **USE_LEGACY_HELMET_DETECTION** – เพิ่มใน settings (default `false`) ถ้า `false` จะไม่เรียก helmet_detection ใน `detect_safety_violations()` ใช้เฉพาะ PPE

---

## 1. รายการ Model ในโปรเจกต์

### 1.1 Video AI / Real-time (โหลดจาก `ai_models_service.py`)

| ชื่อในระบบ        | ประเภท              | ไฟล์/แหล่งโหลด        | หมายเหตุ                          |
|-------------------|---------------------|------------------------|-----------------------------------|
| **yolov8n**       | object_detection    | `yolov8n.pt`           | โหลดตอนเริ่มต้น (base model)     |
| **yolov8s**       | object_detection    | `yolov8s.pt`           |                                   |
| **yolov8n-pose**  | pose_estimation     | `yolov8n-pose.pt`      | ใช้ใน process_video_frame        |
| **ppe_detection** | safety_detection    | `models/ppe_detection.pt` | Model ที่เทรนเอง (YOLOv8)      |
| **helmet_detection** | safety_detection | `helmet_detection.pt`  | Legacy – เรียกเฉพาะเมื่อ USE_LEGACY_HELMET_DETECTION=true |
| **smoke_detection**  | environment_detection | `smoke_detection.pt` |  |
| **fall_detection**  | safety_detection   | `fall_detection.pt`    |  |
| **face_recognition** | face_recognition  | InsightFace `buffalo_l` | ไม่ใช่ไฟล์ .pt โหลดจาก InsightFace |

- **รวม 8 configs** ใน `AIModelManager.model_configs` (7 ตัวที่ใช้ไฟล์ .pt / YOLO + 1 InsightFace)
- โหลดแบบ **lazy** ผ่าน `_get_or_load_model()` และ **cache แบบ LRU** จำกัดที่ 3 ตัว เพื่อควบคุม memory

### 1.2 ML Ops / อื่นๆ (คนละสายกับ Video AI)

- **ai_model_registry_service** – เก็บ metadata ใน DB (name, version, model_path) ไม่ได้โหลด weight เอง
- **ml/pipeline.py, ml/ml_ops.py, ml/model_registry.py** – พวก pipeline, registry, A/B test ใช้ไฟล์ `.pkl` / `.pth` / `registry.db`
- **ml/predictive_analytics.py** – forecasting (security_incidents_forecast ฯลฯ)
- **ml/advanced_models.py** – มี path แยก (เช่น `models/yolov8n.pt`, `models/face_recognition`) เป็นอีกชั้นหนึ่ง ไม่ได้ใช้ร่วมกับ `AIModelManager` โดยตรง

---

## 2. ความซับซ้อนของระบบ Model

### 2.1 จุดที่จัดว่าซับซ้อนปานกลาง

- **จำนวน model:** 8 configs ใน service เดียว ไม่กระจายหลายที่
- **การโหลด:** จุดเดียว (`AIModelManager`) มี lazy load + LRU cache ชัดเจน
- **Dependency:** PyTorch, Ultralytics, InsightFace, supervision, deep_sort_realtime เป็น optional มี mock fallback

### 2.2 จุดที่ควรดูแล (ไม่ซับซ้อนมากแต่ควรจัดระเบียบ)

1. **Path ไม่เป็นระบบเดียวกัน**
   - บางตัวใช้แค่ชื่อไฟล์: `yolov8n.pt`, `yolov8s.pt`, `helmet_detection.pt` ฯลฯ
   - บางตัวใช้ prefix: `models/ppe_detection.pt`
   - ทุก path เป็น **relative ต่อ current working directory** (ตอนรัน backend มักเป็นโฟลเดอร์ `IVAP_SERVICE`)  
   → ถ้ารันจากโฟลเดอร์อื่น path อาจผิด

2. **Config ติดอยู่ใน code**
   - `model_configs` อยู่ใน `ai_models_service.py` ทั้งก้อน
   - ค่าเช่น confidence threshold ของ PPE มีส่วนอ่านจาก `settings` (PPE_DETECTION_CONFIDENCE_THRESHOLD) แล้ว แต่ path ยังไม่มาจาก config/env

3. **ความซ้ำของหน้าที่**
   - `detect_safety_violations()` เรียกทั้ง **ppe_detection** และ **helmet_detection** (comment ระบุว่า helmet เป็น legacy)
   - ถ้า PPE model ครอบหมวกได้ดีแล้ว การใช้ helmet_detection คู่กันอาจซ้ำและเพิ่มโหลด

4. **Model อื่นนอก AIModelManager**
   - `ml/advanced_models.py` มี path ของ YOLO / face อีกชุด
   - ML Ops / registry / predictive ใช้ชุด model อื่น (.pkl, .pth) ไม่ได้รวมอยู่ใน `model_configs`

---

## 3. วิธีไปที่ “ดีที่สุด” (แนะนำเป็นขั้น)

### 3.1 จัด path ให้เป็นระบบเดียว (แนะนำทำก่อน)

- กำหนด **base directory** สำหรับ model ไฟล์ (เช่นจาก env หรือ `settings`)
  - ตัวอย่าง: `MODEL_BASE_DIR` หรือ `MODELS_PATH` ใน `.env` (ค่าเริ่มต้นเช่น `./models` หรือ `./`)
- ใน `ai_models_service.py`:
  - รวม path ทุกตัวให้ resolve จาก base นี้
  - ตัวอย่าง: `Path(settings.MODEL_BASE_DIR) / "ppe_detection.pt"`, และใช้ base เดียวกับ yolov8n.pt ถ้าเก็บในโฟลเดอร์เดียวกัน
- ผลลัพธ์: รันจาก cwd ไหนก็ได้ ไม่พึ่งแค่ cwd; เดี๋ยวต่อยอดไป config จากไฟล์/env ได้ง่าย

### 3.2 ย้าย config ออกไป (optional แต่ช่วย long-term)

- ย้าย `model_configs` ออกเป็นอย่างใดอย่างหนึ่ง:
  - **YAML/JSON** ในโฟลเดอร์ config แล้วให้ service อ่านตอนเริ่มต้น หรือ
  - อ่านจาก **env** (เช่นชื่อ model, path, confidence ต่อตัว)
- เก็บใน code แค่ “โครง” (เช่น type: object_detection / face_recognition) ส่วน path, classes, threshold อ่านจาก config
- ข้อดี: เพิ่ม/เปลี่ยน model หรือ threshold โดยไม่ต้องแก้ code

### 3.3 ลดความซ้ำและความสับสน

- **ตัดหรือลดการใช้ helmet_detection** ใน `detect_safety_violations()` ถ้า PPE ใช้จริงและครอบการตรวจจับหมวกแล้ว (อาจเหลือแค่ fallback หรือปิดให้เรียกเฉพาะเมื่อเปิด feature flag)
- **เอกสารให้ชัด** ว่า model ไหน “ต้องมี” (เช่น ppe_detection.pt) กับตัวที่ “ถ้าไม่มีจะ fallback เป็น mock” (yolov8n โหลดจาก Ultralytics ได้)

### 3.4 แยกเอกสาร/สเปกของ “Video AI” กับ “ML อื่นๆ”

- **Video AI:** โฟกัสที่ `AIModelManager` + รายการในตารางข้างบน + path ที่ใช้จริง
- **ML Ops / Predictive / Registry:** อธิบายแยกว่าเป็นชุดคนละระบบ (registry DB, .pkl, .pth) และไม่โหลดใน `ai_models_service`
- จะได้ไม่สับสนว่า “model ทั้งโปรเจกต์” มีกี่สาย และแต่ละสายไปที่ไฟล์/ config ไหน

---

## 4. สรุปคำตอบคำถาม “ซับซ้อนไหม ไปทางไหนดี”

- **ความซับซ้อน:** โดยรวม **ไม่ถึงขั้นซับซ้อนมาก** เพราะจุดโหลดและ config อยู่ที่เดียว (`AIModelManager`), มี cache ชัดเจน และ dependency มี fallback
- **จุดที่ควรจัดระเบียบ:** path ไม่มี base เดียว, config ติดใน code, และความซ้ำระหว่าง PPE กับ helmet_detection
- **วิธีไปที่ดีที่สุด (เรียงตามความสำคัญ):**
  1. **กำหนด base path สำหรับ model (จาก settings/env)** แล้วให้ทุก .pt resolve จาก base นี้
  2. **(ถ้าต้องการยืดหยุ่น)** ย้าย model_configs ออกเป็น YAML/JSON หรือ env
  3. **ลดหรือตัด helmet_detection** ใน safety violations ถ้า PPE ใช้แทนได้แล้ว
  4. **เขียนเอกสารสั้นๆ** แยกระหว่าง “Video AI models” กับ “ML Ops / Predictive models” ให้ชัด

---

## 5. ต้องเทรน PPE ต่อไหม?

| สถานะ | แนะนำ |
|--------|--------|
| **เทรนยังไม่ครบ 50 epochs** (หรือจำนวนที่ตั้งใน .env) | **ควรเทรนต่อ** – รัน `python scripts/train_ppe_model.py --resume` จากโฟลเดอร์ IVAP_SERVICE (ใน .venv) จะโหลด `last.pt` ล่าสุดใน `runs/detect/.../ppe_detection*/weights/` แล้วทำต่อจนครบ epochs |
| **เทรนครบแล้ว** | **ไม่ต้องเทรนต่อ** – ใช้ `best.pt` ที่ copy ไปที่ `models/ppe_detection.pt` ได้เลย |
| **อยากได้คุณภาพดีขึ้น** | เทรนเพิ่ม epochs หรือปรับ dataset / augmentation แล้วเทรนใหม่ (ไม่ใช้ --resume) |

**สรุป:** ถ้ายังหยุดกลางทาง (เช่น 1 epoch) → ใช้ `--resume` เทรนต่อจนครบ; ถ้าครบแล้ว → ไม่ต้องเทรนต่อ

---

## 6. ตรวจสอบ run ppe_detection_gpu_optimized4

**โฟลเดอร์ที่ตรวจ:**  
`IVAP_SERVICE\runs\detect\runs\ppe_detection_gpu_optimized4`

### สิ่งที่พบ

| รายการ | สถานะ |
|--------|--------|
| **args.yaml** | มี – เทรน 300 epochs, imgsz=640, batch=8, device=0 |
| **results.csv** | มี – บันทึกครบ 300 epochs |
| **โฟลเดอร์ weights/** | **ไม่มี** – ในโฟลเดอร์นี้มีแค่ args.yaml กับ results.csv ไม่มี best.pt / last.pt |

จาก `args.yaml` เดิมชี้ไปที่  
`...\ppe_detection_gpu_optimized4\weights\last.pt`  
แต่ตอนนี้ไม่มีโฟลเดอร์ `weights` ใต้ `ppe_detection_gpu_optimized4` แล้ว (อาจถูกลบ/ย้ายหรือไม่ได้เก็บไว้ใน repo)

### เมตริกจาก results.csv (run นี้)

- **Epoch สุดท้าย (300):**  
  mAP50-95 ≈ **0.351**, precision ≈ 0.49, recall ≈ 0.79  
- เทรนครบ **300 epochs** (ดีกว่า run ที่เทรนแค่ 50 epochs โดยจำนวน epochs)

### สรุป: มีโมเดลที่ดีกว่านี้ในระบบไหม

- **ในระบบตอนนี้:**  
  **ไม่มีไฟล์ weight ของ run ppe_detection_gpu_optimized4** (ไม่มี best.pt / last.pt ในโปรเจกต์)  
  ดังนั้นจะ “ใช้โมเดลจาก run นี้” ในระบบไม่ได้จนกว่าจะมีไฟล์ weight กลับมา
- **โมเดลที่ backend ใช้อยู่:**  
  `models/ppe_detection.pt` – ไม่ทราบว่า copy มาจาก run ไหน (อาจเป็น ppe_detection20 หรือ run อื่นที่เทรน ~50 epochs)

### แนะนำ

1. **ถ้ามี backup** ของโฟลเดอร์  
   `runs\detect\runs\ppe_detection_gpu_optimized4\weights\`  
   ให้ copy **best.pt** กลับมาไว้ที่ path นั้น แล้วค่อย copy ไปที่ `models/ppe_detection.pt` เพื่อให้ระบบใช้โมเดล 300 epochs แทนตัวปัจจุบัน
2. **ถ้าไม่มี backup**  
   - ใช้ `models/ppe_detection.pt` ตัวปัจจุบันไปก่อน  
   - ถ้าอยากได้คุณภาพระดับ 300 epochs อีกครั้ง ต้องเทรนใหม่ (หรือเทรนต่อจาก run อื่นที่ยังมี `last.pt`) และคราวนี้เก็บโฟลเดอร์ `weights/` ไว้ให้ครบ
