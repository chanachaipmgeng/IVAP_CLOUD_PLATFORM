# 📦 ข้อมูล Dataset ที่ใช้เทรน PPE Detection Model

**วันที่อัพเดท:** 2026-01-27

---

## 📊 Dataset ปัจจุบัน

### สถานะ
- **Dataset Path:** `IVAP_SERVICE/dataset/ppe/`
- **Training Images:** 17,999 images
- **Total Images:** ~28,250 images
- **Classes:** 5 classes (person, helmet, no_helmet, safety_vest, no_safety_vest)

---

## 🔍 แหล่งที่มาของ Dataset

### 1. **ppe Dataset** (Hugging Face) ⭐
- **Source:** Hugging Face - `jhboyo/ppe-dataset`
- **Link:** https://huggingface.co/datasets/jhboyo/ppe-dataset
- **Size:** ~15,500 images
- **Classes:** 
  - person (0)
  - helmet (1)
- **Format:** YOLO format
- **Download:**
  ```bash
  pip install huggingface_hub
  python scripts/download_ppe_dataset_auto.py --repo-id jhboyo/ppe-dataset
  ```

### 2. **ppe_temp Dataset** (Hugging Face)
- **Source:** Hugging Face (dataset อื่น)
- **Size:** ~12,750 images
- **Classes:**
  - helmet (0) → mapped to helmet (1)
  - head (1) → mapped to no_helmet (2)
  - vest (2) → mapped to safety_vest (3)

### 3. **Class Mapping**
```
ppe dataset:
  - person (0) → person (0)
  - helmet (1) → helmet (1)

ppe_temp dataset:
  - helmet (0) → helmet (1)
  - head (1) → no_helmet (2)
  - vest (2) → safety_vest (3)
```

---

## ⚠️ สถานะ Classes

| Class ID | Class Name | Status | Source |
|----------|-----------|--------|--------|
| **0** | person | ✅ มี | ppe dataset |
| **1** | helmet | ✅ มี | ppe + ppe_temp |
| **2** | no_helmet | ✅ มี | ppe_temp (head) |
| **3** | safety_vest | ✅ มี | ppe_temp (vest) |
| **4** | no_safety_vest | ⚠️ **ไม่มี** | ต้อง annotate เพิ่ม |

---

## 📥 วิธี Download Dataset

### Option 1: Auto Download (แนะนำ)
```bash
cd IVAP_SERVICE

# Install dependency
pip install huggingface_hub

# Download dataset
python scripts/download_ppe_dataset_auto.py --repo-id jhboyo/ppe-dataset
```

### Option 2: Manual Download
1. ไปที่: https://huggingface.co/datasets/jhboyo/ppe-dataset
2. Download dataset
3. Extract ไปที่ `dataset/ppe/`

---

## 🌐 แหล่ง Dataset อื่นๆ ที่แนะนำ

### 1. **Roboflow** ⭐ แนะนำ
- **URL:** https://roboflow.com/datasets
- **Search:** "PPE detection", "hard hat", "safety vest"
- **Format:** YOLO format (พร้อมใช้)
- **Datasets ที่แนะนำ:**
  - Hard Hat Workers Dataset
  - Safety Equipment Detection
  - Construction Site Safety

### 2. **Kaggle**
- **URL:** https://www.kaggle.com/datasets
- **Search:** "hard hat detection", "PPE", "construction safety"
- **Format:** อาจต้อง convert เป็น YOLO
- **Examples:**
  - Construction Site Safety PPE Detection
  - Hard Hat Detection Dataset

### 3. **Papers with Code**
- **URL:** https://paperswithcode.com/datasets
- **Search:** "PPE detection", "safety equipment"
- **Format:** ต้อง convert

### 4. **Mendeley Data**
- **URL:** https://data.mendeley.com/datasets/zkzghjvpn2
- **Size:** 2,286 images
- **Classes:** helmet, reflective vest
- **Format:** ต้อง convert

---

## 🎯 วิธีเพิ่ม Dataset สำหรับ Class ที่ขาด

### Class 4: no_safety_vest

#### Option 1: ใช้ Logic (แนะนำสำหรับตอนนี้)
```python
# ถ้าพบ person แต่ไม่พบ safety_vest → violation
if person_detected and not safety_vest_detected:
    violation = "no_safety_vest"
```

#### Option 2: Annotate เพิ่มเติม
1. **รวบรวมรูปภาพ:**
   - รูปคนที่ไม่มีเสื้อสะท้อนแสง
   - จาก construction sites
   - จาก dataset ที่มีอยู่

2. **Annotate ด้วย Tools:**
   - **LabelImg:** https://github.com/tzutalin/labelImg
   - **Roboflow Annotate:** https://roboflow.com/annotate
   - **CVAT:** https://cvat.org/

3. **Export เป็น YOLO format:**
   ```
   class_id center_x center_y width height
   4 0.5 0.5 0.3 0.4  # no_safety_vest
   ```

4. **เพิ่มเข้า dataset:**
   ```bash
   # Copy images
   cp new_images/* dataset/ppe/images/train/
   
   # Copy labels
   cp new_labels/* dataset/ppe/labels/train/
   ```

---

## 📊 Dataset Statistics

### ปัจจุบัน
- **Training:** 17,999 images
- **Validation:** 4,749 images
- **Test:** 5,502 images
- **Total:** ~28,250 images

### Class Distribution (ประมาณการ)
- **person (0):** ~8,000 images
- **helmet (1):** ~10,000 images
- **no_helmet (2):** ~5,000 images
- **safety_vest (3):** ~5,000 images
- **no_safety_vest (4):** 0 images (ไม่มี)

---

## ✅ Checklist

- [x] Download dataset จาก Hugging Face
- [x] Merge datasets (ppe + ppe_temp)
- [x] Remap classes เป็น 5 classes
- [x] สร้าง YAML config file
- [ ] ตรวจสอบ class distribution
- [ ] เพิ่ม annotations สำหรับ no_safety_vest (ถ้าต้องการ)
- [x] เริ่มเทรน model

---

## 🚀 ขั้นตอนถัดไป

### 1. ตรวจสอบ Dataset
```bash
cd IVAP_SERVICE
python -c "
from pathlib import Path
from collections import Counter

labels_dir = Path('dataset/ppe/labels/train')
classes = Counter()

for label_file in list(labels_dir.glob('*.txt'))[:1000]:
    for line in open(label_file):
        if line.strip():
            class_id = int(line.split()[0])
            classes[class_id] += 1

print('Class distribution:', dict(sorted(classes.items())))
"
```

### 2. Download Dataset เพิ่มเติม (ถ้าต้องการ)
```bash
# Download จาก Hugging Face
python scripts/download_ppe_dataset_auto.py

# หรือ download จาก Roboflow
# 1. ไปที่ https://roboflow.com/datasets
# 2. Search "PPE detection"
# 3. Download ในรูปแบบ YOLO
# 4. Extract ไปที่ dataset/ppe/
```

### 3. Annotate Class ที่ขาด (no_safety_vest)
```bash
# ใช้ LabelImg
# 1. Install: pip install labelImg
# 2. Run: labelImg
# 3. Annotate รูปที่ไม่มีเสื้อสะท้อนแสง
# 4. Export เป็น YOLO format
```

---

## 📝 สรุป

### Dataset ที่ใช้อยู่
- **Source:** Hugging Face (jhboyo/ppe-dataset) + ppe_temp
- **Status:** ✅ พร้อมใช้งาน
- **Classes:** 4/5 classes (ขาด no_safety_vest)

### แนะนำ
1. **ใช้ dataset ปัจจุบัน** - เพียงพอสำหรับเริ่มต้น
2. **ใช้ logic สำหรับ no_safety_vest** - ถ้าพบ person แต่ไม่พบ vest → violation
3. **เพิ่ม annotations ในอนาคต** - ถ้าต้องการความแม่นยำสูงขึ้น

---

**สถานะ:** ✅ Dataset พร้อมใช้งาน - เริ่มเทรนได้เลย!
