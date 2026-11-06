# 🚀 สถานะการเทรน PPE Detection Model

**วันที่เริ่ม:** 2026-01-27  
**สถานะ:** 🟢 กำลังเทรน...

---

## 📊 การตั้งค่า

### Model Configuration
- **Model Size:** YOLOv8n (nano)
- **Epochs:** 50
- **Image Size:** 1280x1280
- **Batch Size:** 16
- **Device:** CUDA (GPU)

### Dataset
- **Training Images:** 17,999 images
- **Dataset Path:** `IVAP_SERVICE/dataset/ppe/`
- **Classes:** 5 (person, helmet, no_helmet, safety_vest, no_safety_vest) ✅

---

## 🎯 เป้าหมาย

### Phase 1: Quick Training (50 epochs)
- **mAP50:** > 0.5 (สำหรับ 5 classes)
- **False Positive Rate:** < 10%
- **เวลา:** ~2-4 ชั่วโมง (ขึ้นกับ GPU)
- **Classes:** 5 classes (person, helmet, no_helmet, safety_vest, no_safety_vest)

---

## 📁 ไฟล์ที่เกี่ยวข้อง

### Training Output
- **Training Logs:** `IVAP_SERVICE/runs/detect/ppe_detection/`
- **Best Model:** `IVAP_SERVICE/runs/detect/ppe_detection/weights/best.pt`
- **Results CSV:** `IVAP_SERVICE/runs/detect/ppe_detection/results.csv`
- **Final Model:** `IVAP_SERVICE/models/ppe_detection.pt` (จะ copy หลังเทรนเสร็จ)

### Monitoring
- ตรวจสอบ progress: ดูไฟล์ `results.csv`
- ดู confusion matrix: `confusion_matrix.png`
- ดู training curves: `results.png`

---

## ⏱️ เวลาที่คาดหวัง

- **GPU (CUDA):** ~2-4 ชั่วโมง
- **CPU:** ~12-24 ชั่วโมง (ไม่แนะนำ)

---

## 📝 คำสั่งที่ใช้

```bash
cd IVAP_SERVICE
python scripts/train_ppe_model.py \
    --model-size n \
    --epochs 50 \
    --imgsz 1280 \
    --batch 16 \
    --device cuda \
    --force-5-classes
```

**Classes ที่เทรน:**
1. **person** - บุคคล
2. **helmet** - ใส่หมวกนิรภัย
3. **no_helmet** - ไม่ใส่หมวกนิรภัย
4. **safety_vest** - ใส่เสื้อสะท้อนแสง
5. **no_safety_vest** - ไม่ใส่เสื้อสะท้อนแสง

---

## ✅ ขั้นตอนต่อไป

1. **รอให้เทรนเสร็จ** (~2-4 ชั่วโมง)
2. **ตรวจสอบผลลัพธ์:**
   ```bash
   # ดู best model
   ls -lh runs/detect/ppe_detection/weights/best.pt
   
   # ดู training metrics
   cat runs/detect/ppe_detection/results.csv
   ```
3. **Copy model ไปยัง models directory:**
   ```bash
   cp runs/detect/ppe_detection/weights/best.pt models/ppe_detection.pt
   ```
4. **ทดสอบ model:**
   - ใช้ model ใหม่ในระบบ
   - ตรวจสอบความแม่นยำ
   - เปรียบเทียบกับ model เก่า

---

## 🔍 ตรวจสอบสถานะ

### ตรวจสอบว่าเทรนเสร็จหรือยัง:
```bash
# ดูว่า best.pt ถูกสร้างแล้วหรือยัง
ls runs/detect/ppe_detection/weights/best.pt

# ดู training progress
tail -f runs/detect/ppe_detection/results.csv
```

### ตรวจสอบ GPU Usage:
```bash
# Windows
nvidia-smi

# หรือใช้ Python
python -c "import torch; print('CUDA:', torch.cuda.is_available()); print('Device:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU')"
```

---

## ⚠️ หมายเหตุ

- การเทรนจะใช้ GPU memory มาก - ตรวจสอบว่า GPU มี memory เพียงพอ
- หาก GPU memory ไม่พอ ลด batch size เป็น 8 หรือ 4
- การเทรนอาจใช้เวลานาน - อย่าปิด terminal หรือหยุด process

---

**สถานะ:** 🟢 **กำลังเทรน...** (เริ่มใหม่ 2026-01-27 18:05)

### ⚠️ ปัญหาที่พบและแก้ไข
1. **ปัญหา:** ขาด `yaml` module
   - **แก้ไข:** ติดตั้ง `pyyaml` แล้ว ✅

2. **ปัญหา:** ขาด `ultralytics` module (พบเวลา 18:15)
   - **แก้ไข:** กำลังติดตั้ง `ultralytics` ✅
   - **สถานะ:** เริ่มเทรนใหม่แล้ว (18:16)

---

## 📝 หมายเหตุเพิ่มเติม

### เกี่ยวกับ Dataset
- Dataset ปัจจุบันมี **class 1 และ 2** เป็นหลัก (helmet, no_helmet)
- Model จะเทรนด้วย **5 classes** แต่บาง classes อาจมีข้อมูลน้อย
- สำหรับ **no_safety_vest (class 4)**: ระบบจะใช้ logic แทน (ถ้าพบ person แต่ไม่พบ vest → violation)

### การตรวจสอบ Progress
```bash
# ตรวจสอบ training logs
cd IVAP_SERVICE
Get-Content runs/detect/ppe_detection/results.csv -Tail 10

# ตรวจสอบ best model
Test-Path runs/detect/ppe_detection/weights/best.pt
```

---

**สถานะ:** 🟢 **กำลังเทรน...**
