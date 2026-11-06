---
name: AI Architecture Gap Fixes
overview: "แก้ไขช่องว่างและบั๊กที่พบจากการ audit โค้ด AI Architecture ที่ implement ไปแล้ว — ครอบคลุม 4 กลุ่ม: Critical (data mismatch), Security (company scoping), Integration (inference path), UX (frontend polish)"
todos:
  - id: fix-registry-service
    content: "A1: แก้ AIModelRegistryService ให้ is_active=Boolean, เพิ่ม display_name/model_type ใน create_model"
    status: completed
  - id: fix-registry-schema
    content: "A2: แก้ Registry Schema เพิ่มฟิลด์ที่ขาด + is_active เป็น bool"
    status: completed
  - id: fix-back-populates
    content: "A3: แก้ back_populates ให้คู่กันใน CameraModelAssignment"
    status: completed
  - id: create-migration
    content: "A4: สร้าง Alembic migration สำหรับ camera_model_assignment + alter ai_model_registry"
    status: completed
  - id: fix-company-scope
    content: "B1-B2: เพิ่ม company scoping ใน service + routes"
    status: completed
  - id: fix-smoking-unified
    content: "C1: ให้ smoking/detect ผ่าน ai_inference_client"
    status: completed
  - id: fix-deploy-endpoint
    content: "C2: Implement deploy endpoint เชื่อม CameraModelAssignment"
    status: completed
  - id: fix-frontend-polish
    content: "D1-D3: Debounce, error handling, badge, filter, view cameras button"
    status: completed
isProject: false
---

# AI Architecture Gap Fixes

## ผลการวิเคราะห์

จากการ audit โค้ดทั้ง Backend + Frontend + Integration อย่างละเอียด พบช่องว่าง 4 ระดับ:

```mermaid
graph TD
  subgraph critical [Critical - ต้องแก้ก่อน deploy]
    G1["Registry Service: is_active = string\nvs ORM: is_active = Boolean"]
    G2["create_model ไม่ set display_name/model_type\n= IntegrityError ทันที"]
    G3["Schema Response: is_active: str\nvs ORM: bool = serialize ผิด"]
    G4["ไม่มี migration\nสำหรับ camera_model_assignment"]
    G5["back_populates ไม่คู่กัน\nระหว่าง ORM relationship"]
  end

  subgraph security [Security - ต้องแก้ก่อน production]
    G6["Camera-Model API:\nไม่ scope company\nGET/PUT/DELETE"]
    G7["resolve_model_for_camera:\nDB session นอก tenant context"]
    G8["assign_model:\nไม่ validate camera_id\nเป็นของ company"]
  end

  subgraph integration [Integration - เชื่อมให้ครบ]
    G9["resolve_model_for_camera\nถูกสร้างแต่ไม่มีที่เรียก"]
    G10["smoking/detect\nยังใช้ ai_model_manager ตรง"]
    G11["Deploy endpoint\nยัง placeholder"]
  end

  subgraph ux [UX - ปรับปรุง frontend]
    G12["ไม่มี debounce\nบน confidence slider"]
    G13["ขาด error handling\nหลายจุด"]
    G14["ขาดฟีเจอร์ตามแผน:\nbadge, filter, view cameras"]
    G15["Subscription leak\nไม่มี takeUntilDestroyed"]
  end
```

---

## Group A: Critical Data Mismatch (ต้องแก้ก่อน deploy)

### A1. แก้ AIModelRegistryService ให้ตรงกับ ORM ใหม่

ไฟล์: [IVAP_SERVICE/src/services/ai_model_registry_service.py](IVAP_SERVICE/src/services/ai_model_registry_service.py)

**ปัญหา:**
- `create_model()` ตั้ง `is_active="active"` (string) แต่ ORM คือ `Boolean` -> DB error
- `create_model()` ไม่ set `display_name`, `model_type` ซึ่ง ORM เป็น `nullable=False` -> IntegrityError
- `deprecate_model()` ตั้ง `is_active="deprecated"` (string)
- `get_models()` filter `is_active == "active"` (string compare กับ Boolean column)

**แก้ไข:**
- `is_active` ใช้ `True/False` (Boolean) แทนสตริง
- `create_model()` ต้อง set `display_name` = `model_data.name` (fallback) + `model_type` = ค่า default หรือเพิ่มใน schema
- `deprecate_model()` ใช้ `is_active=False`

### A2. แก้ Registry Schema ให้ตรงกับ ORM

ไฟล์: [IVAP_SERVICE/src/schemas/ai_model_registry_schema.py](IVAP_SERVICE/src/schemas/ai_model_registry_schema.py)

**ปัญหา:**
- `AIModelRegistryResponse.is_active: str` แต่ ORM เป็น `bool`
- ขาดฟิลด์ `display_name`, `model_type`, `default_confidence`, `is_builtin`, `company_id`
- `AIModelRegistryCreate` ไม่มี `display_name`, `model_type` (จะ fail เมื่อ ORM enforce NOT NULL)

**แก้ไข:**
- เพิ่มฟิลด์ที่ขาดใน `Create`, `Update`, `Response`
- เปลี่ยน `is_active` เป็น `bool`

### A3. แก้ back_populates ให้คู่กัน

ไฟล์: [IVAP_SERVICE/src/models/camera_model_assignment.py](IVAP_SERVICE/src/models/camera_model_assignment.py)

**ปัญหา:** `model = relationship("AIModelRegistry", lazy="joined")` ไม่มี `back_populates="camera_assignments"` ทำให้ SQLAlchemy mapper อาจ warning

**แก้ไข:** เพิ่ม `back_populates="camera_assignments"`

### A4. สร้าง Alembic migration สำหรับ camera_model_assignment

**ปัญหา:** ไม่มี migration สำหรับตาราง `camera_model_assignment` — ถ้า deploy ด้วย `alembic upgrade head` ตารางจะไม่ถูกสร้าง

**แก้ไข:** สร้าง migration ใหม่ที่:
- สร้างตาราง `camera_model_assignment`
- ALTER `ai_model_registry` ให้ตรงกับ ORM ใหม่ (เพิ่มคอลัมน์ `display_name`, `model_type`, `default_confidence`, `is_builtin`, เปลี่ยน `is_active` เป็น Boolean)

---

## Group B: Security - Company Scoping

### B1. เพิ่ม company scope ใน CameraModelService

ไฟล์: [IVAP_SERVICE/src/services/camera_model_service.py](IVAP_SERVICE/src/services/camera_model_service.py)

**ปัญหา:** `get_assignment_by_id`, `update_assignment`, `remove_assignment` ไม่กรอง `company_id` -> ใครรู้ UUID ก็แก้/ลบข้าม tenant ได้

**แก้ไข:**
- เพิ่ม `company_id` parameter ใน `get_assignment_by_id`, `update_assignment`, `remove_assignment`
- Filter `CameraModelAssignment.company_id == company_id` ในทุก query
- `assign_model`: validate ว่า `model_id` เป็นของ company หรือ global

### B2. ปรับ Routes ให้ส่ง company_id ทุก endpoint

ไฟล์: [IVAP_SERVICE/src/routes/camera_model_routes.py](IVAP_SERVICE/src/routes/camera_model_routes.py)

**ปัญหา:** GET/PUT/DELETE endpoints ไม่ส่ง `company_id` ไป service

**แก้ไข:**
- ดึง `company_id` จาก JWT ทุก endpoint
- ส่งต่อไป service methods
- จับ `IntegrityError` แยกจาก generic `Exception` สำหรับ duplicate

---

## Group C: Integration - เชื่อม Inference กับ Assignment

### C1. ให้ Smoking detect ผ่าน AIInferenceClient

ไฟล์: [IVAP_SERVICE/src/routes/ai_models_routes.py](IVAP_SERVICE/src/routes/ai_models_routes.py)

**ปัญหา:** `POST /smoking/detect` ยังใช้ `ai_model_manager.detect_smoking_violations` ตรง — ไม่ผ่าน inference client

**แก้ไข:** เปลี่ยนเป็น `ai_inference_client` (หรืออย่างน้อยให้ consistent กับ PPE/smoke)

### C2. Deploy endpoint เชื่อมกับ CameraModelAssignment

ไฟล์: [IVAP_SERVICE/src/routes/ai_model_registry_routes.py](IVAP_SERVICE/src/routes/ai_model_registry_routes.py)

**ปัญหา:** `POST /{model_id}/deploy` เป็น placeholder ไม่ใช้ `deploy_request.camera_ids`

**แก้ไข:** Implement ให้สร้าง `CameraModelAssignment` สำหรับ `camera_ids` ที่ส่งมา (ใช้ `CameraModelService.assign_model`)

---

## Group D: UX Frontend Polish

### D1. Debounce + Error handling + Subscription cleanup

ไฟล์: `camera-ai-config.component.ts`

- เพิ่ม debounce บน `updateThreshold` (ป้องกัน API ยิงทุก slider change)
- แทน `alert()` ด้วย error signal แสดงใน template
- เพิ่ม `DestroyRef` + `takeUntilDestroyed()` สำหรับ subscriptions
- เพิ่ม loading state ตอน assign/toggle/delete

### D2. เพิ่มฟีเจอร์ตามแผนที่ยังขาด

ไฟล์: `camera-ai-config.component.ts` + `.html`

- Badge จำนวน active models ต่อกล้องในรายการซ้าย
- Filter กล้องตาม type/status (dropdown)
- แยกแสดง RTSP vs Browser camera ชัดเจนกว่า

### D3. หน้า AI Models: ปุ่มดูกล้อง

ไฟล์: `ai-models.component.ts` + `.html`

- เพิ่มปุ่ม "View Cameras" ต่อ registry model ที่เรียก `getModelCameras`
- แก้ N+1 pattern: ใช้ batch API หรือ backend aggregate

---

## ลำดับความสำคัญ

- **ต้องทำก่อน deploy:** Group A (A1-A4) -- ไม่งั้น API พัง
- **ก่อน production:** Group B (B1-B2) -- security hole
- **ทำเมื่อพร้อม:** Group C (C1-C2) -- เชื่อมให้ครบ
- **Nice to have:** Group D (D1-D3) -- UX polish
