# วิเคราะห์การเพิ่ม PPE Detection System
## ตรวจจับหมวกนิรภัย (Helmet) และเสื้อสะท้อนแสง (Reflective Vest)

---

## 📋 สรุปการวิเคราะห์โปรเจ็ค

### โครงสร้างที่มีอยู่แล้ว

#### Backend (IVAP_SERVICE)
1. **AI Models Service** (`src/services/ai_models_service.py`)
   - มีระบบจัดการ AI models อยู่แล้ว
   - รองรับ YOLOv8 สำหรับ object detection
   - มี mock models สำหรับ helmet_detection อยู่แล้ว (แต่ยังไม่ได้ implement จริง)
   - มี `detect_safety_violations()` ที่รองรับ helmet detection

2. **Safety Models** (`src/models/safety_models.py`)
   - มี `SafetyViolation` model อยู่แล้ว
   - รองรับ `SafetyViolationType.HELMET` และ `SafetyViolationType.SAFETY_VEST`
   - มี database schema พร้อมแล้ว

3. **Safety Routes** (`src/routes/safety_routes.py`)
   - มี API endpoints สำหรับจัดการ safety violations
   - รองรับ CRUD operations

4. **Video Analytics** (`src/routes/ai_models_routes.py`)
   - มี endpoint `/models/{model_id}/detect` สำหรับตรวจจับ objects
   - มี endpoint `/process-frame` สำหรับประมวลผลวิดีโอเฟรม

#### Frontend (IVAP_WEB)
1. **Face Detection Service** (`src/app/core/services/face-detection.service.ts`)
   - มีระบบตรวจจับใบหน้าอยู่แล้ว
   - ใช้ face-api.js

2. **Worker Safety Service** (`src/app/core/services/worker-safety.service.ts`)
   - มี service สำหรับจัดการ safety violations
   - รองรับ signals และ observables

3. **Video Analytics Components**
   - มี components สำหรับแสดงผลวิดีโอและ detection results
   - มี face-recognition component ที่แสดงผล detection บน canvas

---

## 🎯 สิ่งที่ต้องเพิ่ม/แก้ไข

### 1. Backend (API)

#### 1.1 เพิ่ม PPE Detection Model
**ไฟล์:** `IVAP_SERVICE/src/services/ai_models_service.py`

**สิ่งที่ต้องทำ:**
- เพิ่ม PPE detection model ใน `model_configs`
- Implement `detect_ppe()` method
- เพิ่ม logic สำหรับตรวจจับหมวกนิรภัยและเสื้อสะท้อนแสง

```python
# เพิ่มใน model_configs
"ppe_detection": {
    "path": "ppe_detection.pt",  # หรือใช้ YOLOv8 ที่ train แล้ว
    "type": "safety_detection",
    "classes": ["person", "helmet", "no_helmet", "safety_vest", "no_safety_vest"],
    "confidence_threshold": 0.6
}
```

#### 1.2 เพิ่ม PPE Detection Method
**ไฟล์:** `IVAP_SERVICE/src/services/ai_models_service.py`

**สิ่งที่ต้องทำ:**
- เพิ่ม method `detect_ppe()` ที่ตรวจจับ PPE
- อัปเดต `detect_safety_violations()` ให้รองรับ PPE detection
- เพิ่ม logic สำหรับตรวจสอบว่ามีทั้งหมวกและเสื้อหรือไม่

```python
async def detect_ppe(self, image: np.ndarray, camera_id: str) -> Dict[str, Any]:
    """ตรวจจับ PPE (หมวกนิรภัยและเสื้อสะท้อนแสง)"""
    results = {
        "helmet_detected": False,
        "safety_vest_detected": False,
        "violations": [],
        "detections": []
    }
    
    # ตรวจจับ PPE
    ppe_detections = await self.detect_objects(image, "ppe_detection")
    
    for detection in ppe_detections:
        if detection["class_name"] == "helmet":
            results["helmet_detected"] = True
        elif detection["class_name"] == "safety_vest":
            results["safety_vest_detected"] = True
        elif detection["class_name"] == "no_helmet":
            results["violations"].append({
                "type": "helmet_violation",
                "severity": "high",
                "message": "Person detected without helmet",
                "camera_id": camera_id,
                "detection": detection
            })
        elif detection["class_name"] == "no_safety_vest":
            results["violations"].append({
                "type": "safety_vest_violation",
                "severity": "high",
                "message": "Person detected without safety vest",
                "camera_id": camera_id,
                "detection": detection
            })
    
    results["detections"] = ppe_detections
    return results
```

#### 1.3 เพิ่ม PPE Detection Endpoint
**ไฟล์:** `IVAP_SERVICE/src/routes/ai_models_routes.py`

**สิ่งที่ต้องทำ:**
- เพิ่ม endpoint `/models/ppe_detection/detect` สำหรับตรวจจับ PPE
- เพิ่ม endpoint `/ppe/detect` สำหรับตรวจจับ PPE โดยเฉพาะ

```python
@router.post("/ppe/detect", response_model=PPEDetectionResponse)
async def detect_ppe(
    request: DetectionRequest,
    current_user: dict = Depends(authenticate_jwt),
    db: AsyncSession = Depends(get_db)
):
    """ตรวจจับ PPE (หมวกนิรภัยและเสื้อสะท้อนแสง)"""
    # Decode image
    # Call detect_ppe()
    # Return results
```

#### 1.4 เพิ่ม PPE Detection Schema
**ไฟล์:** `IVAP_SERVICE/src/schemas/video_analytics_schema.py`

**สิ่งที่ต้องทำ:**
- เพิ่ม `PPEDetectionResponse` schema
- เพิ่ม `PPEViolation` schema

```python
class PPEDetectionResponse(BaseModel):
    camera_id: str
    helmet_detected: bool
    safety_vest_detected: bool
    violations: List[Dict[str, Any]] = []
    detections: List[Dict[str, Any]] = []
    processing_time: float
    timestamp: Optional[str] = None
```

#### 1.5 อัปเดต Safety Violation Controller
**ไฟล์:** `IVAP_SERVICE/src/controllers/safety_controller.py` (ถ้ามี)

**สิ่งที่ต้องทำ:**
- เพิ่ม logic สำหรับบันทึก PPE violations ลง database
- เชื่อมต่อกับ `SafetyViolation` model

---

### 2. Frontend (UI)

#### 2.1 เพิ่ม PPE Detection Service
**ไฟล์:** `IVAP_WEB/src/app/core/services/ppe-detection.service.ts` (สร้างใหม่)

**สิ่งที่ต้องทำ:**
- สร้าง service สำหรับเรียก PPE detection API
- จัดการ state ของ PPE detection results
- รองรับ real-time detection

```typescript
@Injectable({
  providedIn: 'root'
})
export class PPEDetectionService {
  private http = inject(HttpClient);
  private apiUrl = `${environment.apiUrl}/ai-models`;

  async detectPPE(imageData: string, cameraId?: string): Promise<PPEDetectionResult> {
    // Call API
  }

  async detectPPEFromVideo(videoElement: HTMLVideoElement): Promise<PPEDetectionResult> {
    // Capture frame and detect
  }
}
```

#### 2.2 เพิ่ม PPE Detection Models
**ไฟล์:** `IVAP_WEB/src/app/core/models/ppe-detection.model.ts` (สร้างใหม่)

**สิ่งที่ต้องทำ:**
- สร้าง interfaces สำหรับ PPE detection results
- สร้าง types สำหรับ PPE violations

```typescript
export interface PPEDetectionResult {
  cameraId: string;
  helmetDetected: boolean;
  safetyVestDetected: boolean;
  violations: PPEViolation[];
  detections: Detection[];
  processingTime: number;
  timestamp?: string;
}

export interface PPEViolation {
  type: 'helmet_violation' | 'safety_vest_violation';
  severity: 'low' | 'medium' | 'high' | 'critical';
  message: string;
  confidence: number;
  bbox: [number, number, number, number];
}
```

#### 2.3 สร้าง PPE Detection Component
**ไฟล์:** `IVAP_WEB/src/app/features/portal/safety/ppe-detection/ppe-detection.component.ts` (สร้างใหม่)

**สิ่งที่ต้องทำ:**
- สร้าง component สำหรับแสดง PPE detection
- แสดงผลวิดีโอพร้อม detection overlay
- แสดงผล violations และ statistics

**โครงสร้าง Component:**
```typescript
@Component({
  selector: 'app-ppe-detection',
  standalone: true,
  imports: [CommonModule, FormsModule, ...],
  templateUrl: './ppe-detection.component.html',
  styleUrls: ['./ppe-detection.component.scss']
})
export class PPEDetectionComponent {
  // Video element
  // Canvas for drawing detections
  // Detection results
  // Statistics
  // Violations list
}
```

#### 2.4 อัปเดต Safety Dashboard
**ไฟล์:** `IVAP_WEB/src/app/features/portal/safety/safety-dashboard/` (ถ้ามี)

**สิ่งที่ต้องทำ:**
- เพิ่ม section สำหรับ PPE detection
- แสดง PPE violation statistics
- แสดง real-time PPE detection results

#### 2.5 เพิ่ม PPE Detection Overlay
**ไฟล์:** `IVAP_WEB/src/app/shared/components/ppe-detection-overlay/` (สร้างใหม่)

**สิ่งที่ต้องทำ:**
- สร้าง overlay component สำหรับแสดง PPE detection บนวิดีโอ
- วาด bounding boxes สำหรับ helmet และ safety vest
- แสดง violation warnings

```typescript
@Component({
  selector: 'app-ppe-detection-overlay',
  standalone: true,
  template: `
    <canvas #overlayCanvas></canvas>
  `
})
export class PPEDetectionOverlayComponent {
  @Input() detections: PPEDetectionResult[] = [];
  @Input() videoElement?: HTMLVideoElement;
  
  drawDetections() {
    // Draw bounding boxes
    // Draw labels
    // Draw violation warnings
  }
}
```

#### 2.6 เพิ่ม PPE Detection Statistics
**ไฟล์:** `IVAP_WEB/src/app/shared/components/ppe-statistics/` (สร้างใหม่)

**สิ่งที่ต้องทำ:**
- แสดงสถิติการตรวจจับ PPE
- แสดงจำนวน violations
- แสดง compliance rate

---

### 3. Database

#### 3.1 อัปเดต Safety Violation Type
**ไฟล์:** `IVAP_SERVICE/src/models/safety_models.py`

**สิ่งที่ต้องทำ:**
- ตรวจสอบว่า `SafetyViolationType` รองรับ `HELMET` และ `SAFETY_VEST` แล้ว
- ถ้ายังไม่มี ให้เพิ่ม

**สถานะ:** ✅ มีอยู่แล้ว (`HELMET` และ `SAFETY_VEST`)

#### 3.2 Migration (ถ้าจำเป็น)
**ไฟล์:** `IVAP_SERVICE/alembic/versions/xxxx_add_ppe_detection.py` (สร้างใหม่)

**สิ่งที่ต้องทำ:**
- ถ้ามีการเปลี่ยนแปลง schema ให้สร้าง migration
- เพิ่ม indexes สำหรับ PPE detection queries

---

### 4. Model Training/Integration

#### 4.1 PPE Detection Model
**สิ่งที่ต้องทำ:**
- Train หรือ download PPE detection model (YOLOv8)
- Classes ที่ต้องตรวจจับ:
  - `person`
  - `helmet`
  - `no_helmet`
  - `safety_vest`
  - `no_safety_vest`
- วาง model file ใน `IVAP_SERVICE/models/ppe_detection.pt`

#### 4.2 Model Integration
**ไฟล์:** `IVAP_SERVICE/src/services/ai_models_service.py`

**สิ่งที่ต้องทำ:**
- โหลด PPE detection model ใน `_load_custom_models()`
- ใช้ YOLO หรือ custom model สำหรับ PPE detection

---

## 📝 Checklist การพัฒนา

### Backend
- [ ] เพิ่ม PPE detection model config
- [ ] Implement `detect_ppe()` method
- [ ] เพิ่ม PPE detection endpoint
- [ ] เพิ่ม PPE detection schema
- [ ] อัปเดต `detect_safety_violations()` ให้รองรับ PPE
- [ ] เพิ่ม logic สำหรับบันทึก PPE violations
- [ ] Test PPE detection API

### Frontend
- [ ] สร้าง PPE detection service
- [ ] สร้าง PPE detection models/interfaces
- [ ] สร้าง PPE detection component
- [ ] สร้าง PPE detection overlay component
- [ ] สร้าง PPE statistics component
- [ ] อัปเดต safety dashboard
- [ ] เพิ่ม routing สำหรับ PPE detection page
- [ ] Test PPE detection UI

### Model & Integration
- [ ] Download/Train PPE detection model
- [ ] วาง model file ในตำแหน่งที่ถูกต้อง
- [ ] Test model loading
- [ ] Test detection accuracy

### Testing
- [ ] Unit tests สำหรับ PPE detection service
- [ ] Integration tests สำหรับ PPE detection API
- [ ] E2E tests สำหรับ PPE detection flow
- [ ] Performance testing

---

## 🔧 Technical Details

### API Endpoints ที่ต้องเพิ่ม

1. **POST `/api/v1/ai-models/ppe/detect`**
   - Request: `DetectionRequest` (image_data, camera_id)
   - Response: `PPEDetectionResponse`
   - ตรวจจับ PPE จากภาพ

2. **POST `/api/v1/ai-models/models/ppe_detection/detect`**
   - Request: `DetectionRequest`
   - Response: `DetectionResponse`
   - ใช้ PPE detection model โดยตรง

3. **GET `/api/v1/safety/violations?type=helmet|safety_vest`**
   - ดึง PPE violations (มีอยู่แล้ว แต่ต้องทดสอบ)

### Frontend Routes ที่ต้องเพิ่ม

1. `/safety/ppe-detection` - หน้า PPE detection
2. `/safety/ppe-detection/live` - Live PPE detection
3. `/safety/ppe-detection/history` - ประวัติ PPE violations

### Dependencies ที่ต้องเพิ่ม

**Backend:**
- YOLOv8 (มีอยู่แล้ว)
- OpenCV (มีอยู่แล้ว)
- NumPy (มีอยู่แล้ว)

**Frontend:**
- ไม่ต้องเพิ่ม dependencies ใหม่ (ใช้ Angular และ services ที่มีอยู่)

---

## 📊 Data Flow

### PPE Detection Flow

```
1. Video Frame/Image
   ↓
2. PPE Detection API
   ↓
3. AI Model (YOLOv8 PPE)
   ↓
4. Detection Results
   ├─ Helmet Detected: Yes/No
   ├─ Safety Vest Detected: Yes/No
   └─ Violations: List
   ↓
5. Save to Database (SafetyViolation)
   ↓
6. Send to Frontend (WebSocket/HTTP)
   ↓
7. Display on UI
   ├─ Video Overlay (Bounding Boxes)
   ├─ Violations List
   └─ Statistics
```

---

## 🎨 UI/UX Considerations

### PPE Detection Component UI

1. **Video Display Area**
   - แสดงวิดีโอพร้อม detection overlay
   - วาด bounding boxes สำหรับ:
     - 🟢 สีเขียว: มี PPE (helmet + vest)
     - 🔴 สีแดง: ไม่มี PPE (violation)
   - แสดง labels: "Helmet ✓", "Vest ✓", "No Helmet ✗", "No Vest ✗"

2. **Statistics Panel**
   - จำนวนคนที่สวม PPE
   - จำนวนคนที่ไม่สวม PPE
   - Compliance rate (%)
   - Violations count

3. **Violations List**
   - แสดงรายการ violations
   - แสดงภาพ snapshot
   - แสดง timestamp
   - แสดง severity

4. **Controls**
   - Start/Stop detection
   - Select camera
   - Adjust confidence threshold
   - Enable/Disable auto-alert

---

## 🚀 Implementation Priority

### Phase 1: Backend Foundation
1. เพิ่ม PPE detection model config
2. Implement `detect_ppe()` method
3. เพิ่ม PPE detection endpoint
4. Test API

### Phase 2: Frontend Basic
1. สร้าง PPE detection service
2. สร้าง PPE detection component (basic)
3. แสดงผล detection results
4. Test UI

### Phase 3: Advanced Features
1. เพิ่ม real-time detection
2. เพิ่ม overlay drawing
3. เพิ่ม statistics
4. เพิ่ม violation management

### Phase 4: Integration & Polish
1. เชื่อมต่อกับ safety dashboard
2. เพิ่ม notifications/alerts
3. เพิ่ม reporting
4. Performance optimization

---

## 📚 References

### Existing Code References

1. **AI Models Service:**
   - `IVAP_SERVICE/src/services/ai_models_service.py`
   - Method: `detect_safety_violations()`

2. **Safety Models:**
   - `IVAP_SERVICE/src/models/safety_models.py`
   - Model: `SafetyViolation`

3. **Face Detection Component:**
   - `IVAP_WEB/src/app/shared/components/face-recognition/`
   - ใช้เป็น template สำหรับ PPE detection component

4. **Worker Safety Service:**
   - `IVAP_WEB/src/app/core/services/worker-safety.service.ts`
   - ใช้เป็น reference สำหรับ PPE detection service

---

## ⚠️ Notes & Considerations

1. **Model Performance:**
   - ต้องทดสอบ accuracy ของ PPE detection model
   - อาจต้อง fine-tune model สำหรับสภาพแวดล้อมเฉพาะ

2. **Real-time Processing:**
   - ต้องพิจารณา performance สำหรับ real-time detection
   - อาจต้องใช้ GPU acceleration

3. **False Positives:**
   - ต้องมี mechanism สำหรับจัดการ false positives
   - อาจต้องมี manual review system

4. **Compliance Rules:**
   - ต้องกำหนด rules สำหรับ PPE compliance
   - เช่น: ต้องมีทั้ง helmet และ vest หรือไม่

5. **Alert System:**
   - ต้องเชื่อมต่อกับ notification system
   - แจ้งเตือนเมื่อพบ violations

---

## ✅ สรุป

โปรเจ็คนี้มีโครงสร้างพื้นฐานสำหรับ PPE detection อยู่แล้ว:
- ✅ Database models (SafetyViolation)
- ✅ API structure (AI models routes)
- ✅ Frontend services (Worker Safety Service)
- ✅ UI components (Face Recognition component)

**สิ่งที่ต้องทำหลักๆ:**
1. เพิ่ม PPE detection model และ logic ใน backend
2. สร้าง PPE detection component ใน frontend
3. เชื่อมต่อทุกส่วนเข้าด้วยกัน
4. Test และ optimize

**Estimated Development Time:**
- Backend: 2-3 days
- Frontend: 3-4 days
- Integration & Testing: 2-3 days
- **Total: ~7-10 days**











