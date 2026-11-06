# เตรียมสภาพแวดล้อมและเทรนโมเดลตรวจจับ (IVAP)

เอกสารนี้สรุปวิธีติดตั้งแพ็กเกจสำหรับเทรน และคำสั่งหลักของแต่ละโมเดลใน `IVAP_SERVICE`  
โฟลเดอร์ `dataset/` และ `runs/` ถูก ignore ใน git — สร้างโครงไดเรกทอรีบนเครื่องคุณเองตามด้านล่าง

---

## 1. สภาพแวดล้อม Python

รันจากโฟลเดอร์ **`IVAP_SERVICE`** (สคริปต์ส่วนใหญ่ `chdir` ไปที่นั่นให้แล้ว)

**ทางเลือกติดตั้งแพ็กเกจเทรน (เบา):**

```bash
pip install -r requirements-train.txt
```

**หรือ** ใช้สภาพแวดล้อม GPU เต็มชุด: `pip install -r requirements-gpu.txt` (มี `ultralytics`, `torch` ตามไฟล์นั้น)

ตรวจสอบ:

```bash
python -c "import ultralytics, yaml; print('ok')"
```

---

## 2. โมเดลการล้ม (Fall / YOLOv8)

### โครง dataset (สร้างใต้ `IVAP_SERVICE/dataset/fall/`)

สคริปต์รองรับ **สองแบบ** (เลือกอย่างใดอย่างหนึ่ง):

**แบบ YOLO แบน (มาตรฐาน):**

```text
dataset/fall/
  images/train/   # รูปตรงในโฟลเดอร์นี้
  images/val/
  labels/train/
  labels/val/
```

**แบบ Roboflow export (โฟลเดอร์ `images`/`labels` คู่กัน):**

```text
dataset/fall/
  images/train/images/
  images/train/labels/
  images/valid/images/   # หรือใช้ val แทน valid ก็ได้
  images/valid/labels/
```

- **คลาสเริ่มต้น:** `standing`, `sitting`, `lying`, `falling` → id ใน label ต้องเป็น `0,1,2,3` ตามลำดับ  
- Runtime นับ violation เมื่อชื่อคลาสสอดคล้องกฎใน `ai_models_service._is_fall_detection_positive` (เช่น falling / fall / slip_fall)  
- สคริปต์จะสร้าง `dataset/fall/fall_dataset.yaml` ให้อัตโนมัติเมื่อรันเทรน

### คำสั่ง

```bash
cd IVAP_SERVICE

# ตรวจว่าโฟลเดอร์และจำนวนรูปพอ (ไม่รันเทรน)
python scripts/train_fall_model.py --validate-only

# เทรน (GPU ถ้ามี CUDA)
python scripts/train_fall_model.py --epochs 50 --model-size n

# CPU โดยตรง
python scripts/train_fall_model.py --epochs 50 --device cpu --batch 4

# เปลี่ยนชื่อคลาส (ต้องตรงกับ id ใน label)
python scripts/train_fall_model.py --classes standing,sitting,lying,falling
```

ผลลัพธ์: คัดลอก `best.pt` → **`models/fall_detection.pt`**

ถ้าเทรนแบบคลาสเดียวชื่อ `person` แทน `falling` ให้ตั้ง env **`FALL_DETECTION_EXTRA_POSITIVE_CLASS_NAMES=person`** ให้ API/Safety นับเป็น violation — หรือเทรนใหม่ด้วย `--classes falling` ให้สอดคล้องค่าเริ่มต้นของ backend

ตรวจหลังเทรน:

```bash
python scripts/verify_fall_model.py
```

รายละเอียดไฟล์น้ำหนักและ env: `IVAP_SERVICE/models/FALL_MODEL.txt`

---

## 3. โมเดลอื่น (อ้างอิงสคริปต์)

| งาน | สคริปต์หลัก | น้ำหนักปลายทาง (ค่าเริ่มต้น) |
|-----|-------------|-------------------------------|
| สูบบุหรี่ | `scripts/train_smoking_model.py` | `models/smoking_detection.pt` |
| ควัน/ไฟ | `scripts/train_smoke_fire_model.py` | ตามสคริปต์ / `models/SMOKE_FIRE_MODEL.txt` |
| PPE | `scripts/train_ppe_model.py` และสคริปต์ `train_ppe_*.py` | `models/ppe_detection.pt` |

คู่มือ PPE ละเอียด: `IVAP_SERVICE/docs/guides/PPE_MODEL_TRAINING_GUIDE.md`

---

## 4. หมายเหตุ

- โฟลเดอร์ **`runs/detect/`** เก็บ log/plot จาก Ultralytics — อย่า commit (ถูก ignore)  
- ไฟล์ **`*.pt`** ถูก ignore — แชร์น้ำหนักผ่านที่เก็บภายนอก repo ตามนโยบายทีม  
- หน้าทดสอบ API หลังมีน้ำหนัก: [PORTAL_AI_DETECTION_PAGES.md](PORTAL_AI_DETECTION_PAGES.md)
