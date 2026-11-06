# 🎯 คำแนะนำการเทรน Model สำหรับ PPE Detection

**วันที่:** 2026-01-27  
**สถานะปัจจุบัน:** Model train แค่ 2 epochs, mAP50 = 0.417 (ต่ำมาก)

---

## ⚠️ สถานะปัจจุบัน

- **Model Accuracy:** mAP50 = 0.417 (ต่ำมาก - ควร > 0.7)
- **Training Status:** Train แค่ 2 epochs (ไม่เพียงพอ)
- **ผลกระทบ:** False positives สูง (~15-20%), False negatives สูง

---

## ✅ ควรเทรนเพิ่มหรือไม่?

### **คำตอบ: ควรเทรนเพิ่มอย่างเร่งด่วน** ⚠️

**เหตุผล:**
1. **mAP50 = 0.417 ต่ำมาก** - ควร > 0.7 สำหรับ production
2. **Train แค่ 2 epochs ไม่เพียงพอ** - ควร train 50-100 epochs
3. **ผลกระทบสูงสุด** - การเทรน model จะเพิ่มความแม่นยำ 30-50%
4. **เป็น Priority #1** - ตามรายงาน PPE_DETECTION_PERFORMANCE_ANALYSIS.md

---

## 📋 แผนการเทรน

### Option 1: Quick Training (แนะนำสำหรับเริ่มต้น)
```bash
cd IVAP_SERVICE
python scripts/train_ppe_model.py \
    --model-size n \
    --epochs 50 \
    --imgsz 1280 \
    --batch 16 \
    --device cuda
```

**เวลา:** ~2-4 ชั่วโมง (ขึ้นกับ GPU)  
**ผลลัพธ์:** mAP50 ~0.5-0.6

---

### Option 2: Full Training (แนะนำสำหรับ production)
```bash
cd IVAP_SERVICE
python scripts/train_ppe_model.py \
    --model-size s \
    --epochs 100 \
    --imgsz 1280 \
    --batch 16 \
    --device cuda \
    --patience 20
```

**เวลา:** ~6-12 ชั่วโมง (ขึ้นกับ GPU)  
**ผลลัพธ์:** mAP50 ~0.7-0.8

---

### Option 3: Extended Training (สำหรับความแม่นยำสูงสุด)
```bash
cd IVAP_SERVICE
python scripts/train_ppe_model.py \
    --model-size m \
    --epochs 200 \
    --imgsz 1280 \
    --batch 8 \
    --device cuda \
    --patience 30
```

**เวลา:** ~24-48 ชั่วโมง (ขึ้นกับ GPU)  
**ผลลัพธ์:** mAP50 ~0.8-0.9

---

## 🔍 ตรวจสอบ Dataset

ก่อนเทรน ตรวจสอบว่า dataset พร้อมหรือไม่:

```bash
# ตรวจสอบ dataset structure
ls -la dataset/ppe/images/train/
ls -la dataset/ppe/labels/train/

# ตรวจสอบจำนวนรูปภาพ
find dataset/ppe/images/train -name "*.jpg" | wc -l
find dataset/ppe/labels/train -name "*.txt" | wc -l
```

**ข้อกำหนดขั้นต่ำ:**
- Training images: อย่างน้อย 100 รูป (แนะนำ: 500+)
- Validation images: 20% ของ training set
- Test images: 10% ของ training set

---

## 📊 Monitoring Training

ระหว่างเทรน ตรวจสอบ:
1. **Loss values** - ควรลดลงเรื่อยๆ
2. **mAP50** - ควรเพิ่มขึ้นเรื่อยๆ
3. **Validation metrics** - ตรวจสอบไม่ให้ overfit

**ไฟล์ที่ควรตรวจสอบ:**
- `runs/detect/ppe_detection/results.csv` - Training metrics
- `runs/detect/ppe_detection/weights/best.pt` - Best model
- `runs/detect/ppe_detection/confusion_matrix.png` - Confusion matrix

---

## 🎯 เป้าหมาย

### Phase 1: Quick Training (50 epochs)
- **mAP50:** > 0.5
- **False Positive Rate:** < 10%
- **เวลา:** 2-4 ชั่วโมง

### Phase 2: Full Training (100 epochs)
- **mAP50:** > 0.7
- **False Positive Rate:** < 5%
- **เวลา:** 6-12 ชั่วโมง

### Phase 3: Extended Training (200 epochs)
- **mAP50:** > 0.8
- **False Positive Rate:** < 3%
- **เวลา:** 24-48 ชั่วโมง

---

## ⚡ Quick Start

### 1. ตรวจสอบ Dataset
```bash
cd IVAP_SERVICE
python -c "
from pathlib import Path
train_imgs = list(Path('dataset/ppe/images/train').glob('*.jpg'))
print(f'Training images: {len(train_imgs)}')
if len(train_imgs) < 100:
    print('⚠️  Warning: Dataset too small! Need at least 100 images')
"
```

### 2. เริ่มเทรน (Quick Training)
```bash
cd IVAP_SERVICE
python scripts/train_ppe_model.py \
    --model-size n \
    --epochs 50 \
    --imgsz 1280 \
    --batch 16 \
    --device cuda
```

### 3. ตรวจสอบผลลัพธ์
```bash
# ดู best model
ls -lh runs/detect/ppe_detection/weights/best.pt

# Copy ไปยัง models directory
cp runs/detect/ppe_detection/weights/best.pt models/ppe_detection.pt
```

---

## 📝 สรุป

### ✅ ควรทำ:
1. **เทรน model ให้ครบ 50-100 epochs** (Priority #1)
2. ตรวจสอบ dataset ก่อนเทรน
3. Monitor training progress
4. ใช้ best model จาก training

### ⚠️ ข้อควรระวัง:
- ต้องมี dataset ที่เพียงพอ (อย่างน้อย 100 รูป)
- ต้องมี GPU สำหรับเทรน (CPU จะช้ามาก)
- ตรวจสอบ validation metrics เพื่อไม่ให้ overfit

### 🎯 ผลลัพธ์ที่คาดหวัง:
- **mAP50:** เพิ่มจาก 0.417 → > 0.7
- **False Positives:** ลดลง 50-70%
- **False Negatives:** ลดลง 30-50%

---

**สถานะ:** ⚠️ **ต้องเทรนเพิ่มอย่างเร่งด่วน**
