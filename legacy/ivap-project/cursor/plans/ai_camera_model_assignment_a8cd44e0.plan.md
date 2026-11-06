---
name: AI Camera Model Assignment
overview: "ปรับปรุงสถาปัตยกรรม AI ให้ยืดหยุ่น: สร้าง ORM สำหรับ AI Model Registry + Camera-Model Assignment, รวม inference path ให้เป็นระบบเดียว, และสร้างหน้าจอ UI ให้ผู้ใช้เลือก AI model ที่จะใช้กับแต่ละกล้อง (ทั้ง RTSP และ browser camera)"
todos:
  - id: p1-orm
    content: "Phase 1.1-1.2: สร้าง ORM models (AIModelRegistry + CameraModelAssignment) + seed built-in models"
    status: completed
  - id: p1-service
    content: "Phase 1.3-1.4: สร้าง CameraModelService + API routes (camera-model CRUD)"
    status: completed
  - id: p2-frontend-service
    content: "Phase 2.1: สร้าง Angular model interfaces + CameraModelService"
    status: completed
  - id: p2-ui-page
    content: "Phase 2.2-2.3: สร้างหน้า Camera AI Config + เพิ่ม route/menu"
    status: completed
  - id: p2-enhance
    content: "Phase 2.4: ปรับหน้า AI Models เดิมให้แสดงจำนวนกล้อง"
    status: completed
  - id: p1-manager
    content: "Phase 1.5-1.6: ปรับ AIModelManager ให้ resolve model จาก DB + enhance registry service"
    status: completed
  - id: p3-unified
    content: "Phase 3: Unified inference path - ปรับ detection endpoints ให้รับ camera_id + ผ่าน AIInferenceClient"
    status: completed
isProject: false
---

# AI Architecture Restructure + Camera-Model Assignment UI

## สถานะปัจจุบัน (ปัญหาที่ต้องแก้)

```mermaid
graph LR
  subgraph current [ปัจจุบัน - Fragmented]
    Route1[PPE Route] -->|"direct"| AMM[AIModelManager]
    Route2[Smoke Route] -->|"conditional"| AIC[AIInferenceClient]
    Route3[Face Controller] -->|"direct"| AMM
    AIC -->|"remote"| AIS[AI Service]
    AIC -->|"fallback"| AMM
    AMM -->|"hardcoded configs"| Models[".pt files"]
    Registry["Registry Service\n(no ORM, placeholder)"] -.->|"ไม่เชื่อม"| AMM
    Camera[Camera / Device] -.->|"ไม่ผูก model"| AMM
  end
```

**ปัญหาหลัก 5 ข้อ:**
1. `AIModelManager.model_configs` hardcode ชื่อ/path โมเดล -- เพิ่มโมเดลใหม่ต้องแก้โค้ด
2. ORM models สำหรับ `AIModelRegistry` / `CameraModelAssignment` ไม่มีในโค้ด (service มี แต่ import fail)
3. ไม่มีการผูกกล้องกับ AI model -- ทุกกล้องใช้ model เดียวกันหมด
4. Inference path กระจาย 3 ทาง (direct AIModelManager / AIInferenceClient / AIEngine) ไม่สม่ำเสมอ
5. ไม่มี UI ให้ผู้ใช้จัดการว่ากล้องไหนใช้ model อะไร

## สถาปัตยกรรมใหม่

```mermaid
graph TB
  subgraph frontend [Frontend - Angular]
    CameraAI["Camera AI Config Page\n/portal/camera-ai-config"]
    ModelReg["Model Registry Page\n/portal/ai-models"]
  end

  subgraph api [Backend API]
    AssignAPI["Camera-Model\nAssignment API"]
    RegistryAPI["Model Registry API\n(existing, enhance)"]
    InferenceAPI["Detection Endpoints\n(PPE/Smoke/Face/...)"]
  end

  subgraph services [Service Layer]
    CMS["CameraModelService\n(NEW)"]
    AIC2["AIInferenceClient\n(unified entry)"]
    AMM2["AIModelManager\n(read config from DB)"]
  end

  subgraph data [Data Layer]
    AIReg["AIModelRegistry\n(ORM - NEW)"]
    CMA["CameraModelAssignment\n(ORM - NEW)"]
    Camera2["Camera\n(existing)"]
  end

  CameraAI --> AssignAPI
  ModelReg --> RegistryAPI
  AssignAPI --> CMS
  InferenceAPI --> AIC2
  AIC2 --> AMM2
  CMS --> CMA
  CMS --> AIReg
  CMA -->|"FK"| Camera2
  CMA -->|"FK"| AIReg
  AMM2 -->|"resolve model\nfrom registry"| AIReg
```

---

## Phase 1: Backend -- ORM + API (สำคัญที่สุด)

### 1.1 สร้าง ORM Models

สร้างไฟล์ใหม่ `IVAP_SERVICE/src/models/ai_model_registry.py`:

```python
class AIModelRegistry(Base):
    __tablename__ = "ai_model_registry"
    id = Column(UUID, primary_key=True, default=uuid4)
    name = Column(String, unique=True, nullable=False)       # e.g. "ppe_detection_v2"
    display_name = Column(String, nullable=False)             # e.g. "PPE Detection v2.0"
    model_type = Column(String, nullable=False)               # "ppe" | "smoke_fire" | "face" | "smoking" | "custom"
    framework = Column(String, default="yolo")                # "yolo" | "insightface" | "onnx"
    model_path = Column(String)                               # relative to MODEL_BASE_DIR
    supported_classes = Column(JSON, default=[])              # ["helmet","no_helmet","person",...]
    default_confidence = Column(Float, default=0.5)
    description = Column(Text)
    is_active = Column(Boolean, default=True)
    company_id = Column(UUID, ForeignKey("company.company_id"), nullable=True)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, onupdate=func.now())
```

สร้างไฟล์ใหม่ `IVAP_SERVICE/src/models/camera_model_assignment.py`:

```python
class CameraModelAssignment(Base):
    __tablename__ = "camera_model_assignment"
    id = Column(UUID, primary_key=True, default=uuid4)
    camera_id = Column(UUID, nullable=False)                  # FK to Camera or Device
    model_id = Column(UUID, ForeignKey("ai_model_registry.id"), nullable=False)
    is_active = Column(Boolean, default=True)
    confidence_threshold = Column(Float, nullable=True)       # override per camera
    schedule = Column(JSON, nullable=True)                    # {"days":["mon","tue"],"start":"08:00","end":"18:00"}
    zones = Column(JSON, nullable=True)                       # detection zones config
    company_id = Column(UUID, ForeignKey("company.company_id"))
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, onupdate=func.now())

    model = relationship("AIModelRegistry")
```

### 1.2 Seed ข้อมูล Built-in Models

เพิ่มใน startup หรือ migration script:

- `ppe_detection` (YOLO, path=`models/ppe_detection.pt`, classes=["person","helmet","no_helmet","safety_vest","no_safety_vest"])
- `smoke_fire_detection` (YOLO, path=`models/smoke_detection.pt`, classes=["smoke","fire"])
- `smoking_detection` (YOLO, path=`models/smoking_detection.pt`, classes=["smoking"])
- `face_recognition` (InsightFace, path=null, framework="insightface")

### 1.3 Camera-Model Assignment Service

สร้าง `IVAP_SERVICE/src/services/camera_model_service.py`:

- `get_assignments(camera_id)` -- โมเดลทั้งหมดที่ผูกกับกล้อง
- `get_cameras_by_model(model_id)` -- กล้องทั้งหมดที่ใช้โมเดลนี้
- `assign_model(camera_id, model_id, confidence_threshold?, schedule?, zones?)`
- `unassign_model(assignment_id)`
- `update_assignment(assignment_id, updates)`
- `get_active_models_for_camera(camera_id)` -- เฉพาะ is_active=True

### 1.4 API Routes

สร้าง `IVAP_SERVICE/src/routes/camera_model_routes.py`:

- `GET /api/v1/camera-models/cameras/{camera_id}/models` -- list assignments
- `POST /api/v1/camera-models/cameras/{camera_id}/models` -- assign model
- `DELETE /api/v1/camera-models/assignments/{id}` -- remove assignment
- `PUT /api/v1/camera-models/assignments/{id}` -- update config
- `GET /api/v1/camera-models/models/{model_id}/cameras` -- cameras using this model
- `GET /api/v1/camera-models/available-models` -- all active models for dropdown

### 1.5 Enhance AIModelManager

แก้ `AIModelManager` ใน [IVAP_SERVICE/src/services/ai_models_service.py](IVAP_SERVICE/src/services/ai_models_service.py):

- เพิ่ม method `resolve_model_for_camera(camera_id, model_type)` -- query DB หา assignment -> load model
- Fallback: ถ้าไม่มี assignment ใช้ default model ตาม `model_type` (backward compat)
- ใช้ `model_path` จาก registry แทน hardcoded `model_configs`

### 1.6 ปรับ AI Model Registry Service

แก้ [IVAP_SERVICE/src/services/ai_model_registry_service.py](IVAP_SERVICE/src/services/ai_model_registry_service.py):
- ลบ `_check_available()` guard เนื่องจากจะมี ORM จริง
- เพิ่ม `get_models_by_type(model_type)` สำหรับ dropdown

---

## Phase 2: Frontend -- Camera AI Config Page

### 2.1 สร้าง Model + Service

`IVAP_WEB/src/app/core/models/camera-model-assignment.model.ts`:

```typescript
export interface CameraModelAssignment {
  id: string;
  camera_id: string;
  model_id: string;
  model: AIModelInfo;
  is_active: boolean;
  confidence_threshold: number | null;
  schedule: ModelSchedule | null;
  zones: DetectionZone[] | null;
}

export interface AIModelInfo {
  id: string;
  name: string;
  display_name: string;
  model_type: 'ppe' | 'smoke_fire' | 'face' | 'smoking' | 'custom';
  supported_classes: string[];
  default_confidence: number;
  is_active: boolean;
}
```

`IVAP_WEB/src/app/core/services/camera-model.service.ts`:
- CRUD methods ตาม API routes ข้างบน
- ใช้ `ApiService` (ไม่ใช้ HttpClient ตรง)

### 2.2 สร้าง Camera AI Configuration Page

`IVAP_WEB/src/app/features/portal/video-analytics-group/camera-ai-config/`

**Layout:**
- ซ้าย: รายการกล้อง (search + filter by type/status)
- ขวา: เลือกกล้องแล้วแสดง AI models ที่ assign + ปุ่มเพิ่ม/ลบ

**Features:**
- Dropdown เลือก AI model จาก registry (filter by model_type)
- ตั้ง confidence threshold ต่อ camera-model pair (slider)
- Toggle เปิด/ปิด model ต่อกล้อง
- Schedule config (optional): วัน/เวลาที่ model ทำงาน
- Badge แสดงจำนวน active models ต่อกล้อง

**แสดง 2 modes:**
- RTSP cameras: แสดง stream URL, status
- Browser cameras: แสดง device label, สถานะ online

### 2.3 เพิ่ม Route

ใน [IVAP_WEB/src/app/features/portal/portal.routes.ts](IVAP_WEB/src/app/features/portal/portal.routes.ts):

```typescript
{ path: 'camera-ai-config', loadComponent: () =>
  import('./video-analytics-group/camera-ai-config/camera-ai-config.component')
  .then(m => m.CameraAiConfigComponent)
}
```

เพิ่มเมนูใน `portal-layout.component.ts` ในกลุ่ม Video Analytics

### 2.4 Enhance Existing AI Models Page

ปรับ [IVAP_WEB/src/app/features/portal/face-recognition/ai-models/](IVAP_WEB/src/app/features/portal/face-recognition/ai-models/):
- เพิ่มคอลัมน์ "จำนวนกล้องที่ใช้" (count from assignments)
- ปุ่ม "ดูกล้องที่ใช้โมเดลนี้"

---

## Phase 3: Unified Inference Path

### 3.1 ปรับ Detection Endpoints

ใน [IVAP_SERVICE/src/routes/ai_models_routes.py](IVAP_SERVICE/src/routes/ai_models_routes.py):

- เพิ่ม optional `camera_id` parameter ในทุก detection endpoint
- เมื่อมี `camera_id` -> resolve model + threshold จาก assignment
- เมื่อไม่มี -> ใช้ default model (backward compat)

### 3.2 Unify ให้ผ่าน AIInferenceClient

ปรับ routes ที่เรียก `ai_model_manager` ตรง ให้ผ่าน `ai_inference_client` แทน:

- `detect_ppe` endpoint -> `ai_inference_client.detect_ppe(image, camera_id)`
- Face routes -> `ai_inference_client.detect_face(image, camera_id)`
- ทำให้ remote/local switching ทำงานครบทุก endpoint

---

## ลำดับ Implementation

1. **Phase 1.1-1.2** -- ORM + seed data (ทำก่อน เพราะเป็นฐาน)
2. **Phase 1.3-1.4** -- Service + API routes
3. **Phase 2.1-2.2** -- Frontend model/service + UI page
4. **Phase 2.3-2.4** -- Route + enhance existing pages
5. **Phase 1.5-1.6** -- Enhance AIModelManager (ต้องระวัง regression)
6. **Phase 3** -- Unified inference path (ทำทีหลัง เพราะ scope ใหญ่และเสี่ยง)
