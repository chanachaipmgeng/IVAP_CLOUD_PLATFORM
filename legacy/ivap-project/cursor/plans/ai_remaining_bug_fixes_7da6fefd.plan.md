---
name: AI Remaining Bug Fixes
overview: "แก้บั๊ก 7 จุดที่พบจากการตรวจ pre-production: 4 จุดใน Backend (fallback model ผิด, confidence ไม่ส่ง, exception กลืน, Pydantic validate None) และ 3 จุดใน Frontend (dead import, dead code, subscription leak)"
todos:
  - id: fix-fallback
    content: "Bug 1: แก้ resolve_model_for_camera fallback ให้ map model_type ไป model_configs key ถูกตัว"
    status: completed
  - id: fix-smoke-threshold
    content: "Bug 2: แก้ _detect_smoke_local ส่ง confidence_threshold"
    status: completed
  - id: fix-deploy-log
    content: "Bug 3: เพิ่ม logger.warning ใน deploy loop"
    status: completed
  - id: fix-pydantic-null
    content: "Bug 4: แก้ supported_classes รองรับ None"
    status: completed
  - id: fix-frontend-cleanup
    content: "Bug 5-7: ลบ dead import/code + เพิ่ม takeUntilDestroyed"
    status: completed
isProject: false
---

# AI Remaining Bug Fixes

## ผลการตรวจสอบ

ตรวจ 26 ไฟล์ทั้ง Backend + Frontend พบว่าส่วนใหญ่ใช้งานได้ แต่มี **7 บั๊กที่ควรแก้** ก่อน deploy:

```mermaid
graph LR
  subgraph backend [Backend - 4 bugs]
    B1["resolve_model_for_camera\nfallback เลือก yolov8n\nแทน model ที่ถูกต้อง"]
    B2["_detect_smoke_local\nไม่ส่ง confidence_threshold"]
    B3["deploy_model loop\nกลืน exception ไม่ log"]
    B4["supported_classes=None\nทำ Pydantic fail"]
  end
  subgraph frontendBugs [Frontend - 3 bugs]
    F1["switchMap import ไม่ใช้"]
    F2["cameraModelCounts\ndead code"]
    F3["loadRegistryModels\nsubscription leak"]
  end
```

---

## Bug 1: resolve_model_for_camera fallback เลือก model ผิด

ไฟล์: [IVAP_SERVICE/src/services/ai_models_service.py](IVAP_SERVICE/src/services/ai_models_service.py)

**ปัญหา:** เมื่อไม่มี assignment ใน DB, fallback วน `model_configs` เทียบ `cfg.get("type") == model_type` แต่ `model_configs` ใช้ type เป็น `"safety_detection"` / `"environment_detection"` ขณะที่ registry ใช้ `"ppe"` / `"smoke_fire"` -- ไม่ match กัน ตก fallback เป็น `yolov8n` เสมอ

**แก้ไข:** เพิ่ม mapping `model_type` -> `model_configs` key:

```python
_TYPE_TO_CONFIG_KEY = {
    "ppe": "ppe_detection",
    "smoke_fire": "smoke_detection",
    "smoking": "smoking_detection",
    "face": "face_recognition",
    "object_detection": "yolov8n",
}
# ใน fallback:
config_key = _TYPE_TO_CONFIG_KEY.get(model_type)
if config_key and config_key in self.model_configs:
    return self.model_configs[config_key]
```

## Bug 2: _detect_smoke_local ไม่ส่ง confidence_threshold

ไฟล์: [IVAP_SERVICE/src/services/ai_inference_client.py](IVAP_SERVICE/src/services/ai_inference_client.py)

**ปัญหา:** `_detect_smoke_local` รับ `confidence_threshold` แต่เรียก `ai_model_manager.detect_environmental_hazards(image_bgr, camera_id)` โดยไม่ส่ง threshold ต่อ

**แก้ไข:** ส่ง threshold ผ่าน (ถ้า `detect_environmental_hazards` รองรับ) หรือเก็บไว้สำหรับ future use

## Bug 3: deploy_model กลืน exception

ไฟล์: [IVAP_SERVICE/src/routes/ai_model_registry_routes.py](IVAP_SERVICE/src/routes/ai_model_registry_routes.py)

**ปัญหา:** ลูป `for cid in camera_ids` จับ `except Exception` แล้ว `skipped += 1` โดยไม่ log

**แก้ไข:** เพิ่ม `logger.warning("Deploy to camera %s skipped: %s", cid, e)`

## Bug 4: supported_classes=None ทำ Pydantic fail

ไฟล์: [IVAP_SERVICE/src/schemas/camera_model_schema.py](IVAP_SERVICE/src/schemas/camera_model_schema.py)

**ปัญหา:** `AIModelBrief.supported_classes: List[str] = []` -- ถ้า ORM return `None` จะ Pydantic validate error

**แก้ไข:** เปลี่ยนเป็น `Optional[List[str]] = []` หรือเพิ่ม validator ที่แปลง None -> []

## Bug 5: switchMap import ไม่ใช้

ไฟล์: `camera-ai-config.component.ts` บรรทัด 6

**แก้ไข:** ลบ `switchMap` จาก import

## Bug 6: cameraModelCounts dead code

ไฟล์: `camera-ai-config.component.ts` บรรทัด 57-63

**ปัญหา:** `cameraModelCounts` computed signal สร้างแล้วไม่ใช้ ค่าเป็น 0 เสมอ

**แก้ไข:** ลบ computed signal นี้ออก

## Bug 7: loadRegistryModels subscription leak

ไฟล์: `ai-models.component.ts` บรรทัด 49-61

**ปัญหา:** `getAvailableModels().subscribe` และ loop `getModelCameraCount().subscribe` ไม่มี `takeUntilDestroyed` -- ถ้า navigate ออกขณะ request ค้าง จะเกิด leak

**แก้ไข:** เพิ่ม `.pipe(takeUntilDestroyed(this.destroyRef))` ก่อน subscribe

---

## สิ่งที่ใช้งานได้แล้ว (ไม่ต้องแก้)

- ORM models (ai_model_registry, camera_model_assignment) -- OK
- Models __init__.py imports + relationships -- OK
- Seed function -- OK, idempotent
- Camera-Model Service (CRUD + company scoping) -- OK
- Camera-Model Routes (7 endpoints + auth + IntegrityError) -- OK
- Registry Service (create/get/update/deprecate/delete) -- OK
- Registry Schema (is_active=bool, display_name, model_type) -- OK
- Camera-Model Schema -- OK (ยกเว้น Bug 4)
- Enums (AIModelType, AIModelFramework) -- OK
- API Router Registration -- OK
- Main.py startup seed -- OK
- Migration file -- OK
- AIInferenceClient (PPE/smoke/face/smoking methods) -- OK (ยกเว้น Bug 2)
- Frontend models + service -- OK
- Camera AI Config page (UI, debounce, error handling, filter, badge) -- OK (ยกเว้น Bug 5-6)
- AI Models page (registry section, camera count, view cameras modal) -- OK (ยกเว้น Bug 7)
- Portal routes + menu -- OK
