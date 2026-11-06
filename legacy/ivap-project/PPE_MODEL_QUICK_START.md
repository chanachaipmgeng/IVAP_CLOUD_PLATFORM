# PPE Model Quick Start Guide
## คู่มือเริ่มต้นใช้งาน PPE Detection Model

---

## 🚀 Quick Start (3 ขั้นตอน)

### ขั้นตอนที่ 1: Download Base Model

**Windows:**
```powershell
cd IVAP_SERVICE
.\scripts\quick_setup_ppe_model.ps1
```

**Linux/Mac:**
```bash
cd IVAP_SERVICE
chmod +x scripts/quick_setup_ppe_model.sh
./scripts/quick_setup_ppe_model.sh
```

**Manual:**
```bash
cd IVAP_SERVICE
python scripts/download_ppe_model.py
```

### ขั้นตอนที่ 2: (Optional) Train Your Own Model

```bash
# Basic training
python scripts/train_ppe_model.py

# With GPU
python scripts/train_ppe_model.py --device cuda --epochs 100

# Custom parameters
python scripts/train_ppe_model.py \
    --model-size s \
    --epochs 200 \
    --imgsz 640 \
    --batch 16 \
    --device cuda
```

### ขั้นตอนที่ 3: Restart Server

```bash
# Restart server เพื่อโหลด model
python run_server.py
```

---

## 📦 Model Options

### Option 1: ใช้ YOLOv8 Base Model (เร็วที่สุด)
- ✅ Download อัตโนมัติ
- ⚠️ ต้อง fine-tune สำหรับ PPE detection
- 📁 Location: `models/yolov8n.pt` (auto-downloaded)

### Option 2: Download Pre-trained PPE Model
- ✅ พร้อมใช้งานทันที
- 📥 Sources:
  - HuggingFace: https://huggingface.co/models?search=ppe
  - Roboflow: https://roboflow.com/models
  - Kaggle: https://www.kaggle.com/datasets?search=ppe
- 📁 Place at: `models/ppe_detection.pt`

### Option 3: Train Your Own Model (แม่นยำที่สุด)
- ✅ Customized สำหรับสภาพแวดล้อมของคุณ
- 📊 ต้องการ dataset
- ⏱️ Training time: 2-24 hours (ขึ้นกับ GPU)

---

## 📁 File Structure

```
IVAP_SERVICE/
├── models/
│   └── ppe_detection.pt          # Trained model (ต้องมี)
├── scripts/
│   ├── download_ppe_model.py     # Download script
│   ├── train_ppe_model.py        # Training script
│   ├── quick_setup_ppe_model.sh  # Quick setup (Linux/Mac)
│   └── quick_setup_ppe_model.ps1 # Quick setup (Windows)
├── dataset/
│   └── ppe/                      # Training dataset (ถ้า train เอง)
│       ├── images/
│       │   ├── train/
│       │   ├── val/
│       │   └── test/
│       └── labels/
│           ├── train/
│           ├── val/
│           └── test/
└── PPE_MODEL_SETUP_GUIDE.md      # คู่มือละเอียด
```

---

## ✅ Verification

### ตรวจสอบว่า Model โหลดสำเร็จ

ดู logs เมื่อ start server:
```
✅ Loaded PPE Detection model from D:\...\models\ppe_detection.pt
```

หรือ:
```
⚠️ PPE model not found at ..., using mock model
```

### Test API

```bash
# Test PPE detection endpoint
curl -X POST "http://localhost:8000/api/v1/ai-models/ppe/detect" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "image_data": "base64_encoded_image",
    "camera_id": "test"
  }'
```

---

## 🔧 Troubleshooting

### Model ไม่โหลด
1. ตรวจสอบว่าไฟล์ `models/ppe_detection.pt` มีอยู่
2. ตรวจสอบว่า ultralytics ติดตั้งแล้ว: `pip install ultralytics`
3. ดู logs สำหรับ error messages

### ต้องการใช้ Mock Model (Development)
- ไม่ต้องทำอะไร - ระบบจะใช้ mock model อัตโนมัติถ้าไม่พบ model file

### Training Failed
1. ตรวจสอบ dataset structure
2. ตรวจสอบว่า labels ถูกต้อง
3. ลด batch size ถ้า memory ไม่พอ

---

## 📚 Documentation

- **Detailed Guide:** `PPE_MODEL_SETUP_GUIDE.md`
- **Scripts README:** `scripts/README_PPE_MODEL.md`
- **API Documentation:** `API_DOCUMENTATION.md`

---

## 🎯 Next Steps

1. ✅ Download หรือ train model
2. ✅ Place model at `models/ppe_detection.pt`
3. ✅ Restart server
4. ✅ Test API endpoint
5. ✅ Use in frontend: `/portal/ppe-detection`

---

## 💡 Tips

- **Development:** ใช้ mock model (ไม่ต้อง download)
- **Production:** ใช้ trained model จาก HuggingFace/Roboflow
- **Custom:** Train model เองสำหรับ accuracy สูงสุด
- **Performance:** ใช้ GPU สำหรับ training และ inference











