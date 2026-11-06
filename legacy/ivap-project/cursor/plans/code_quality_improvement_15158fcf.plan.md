---
name: Code Quality Improvement
overview: วิเคราะห์โครงสร้างโปรเจกต์ IVAP ทั้ง 3 services (Backend, Frontend, AI Service) และเสนอแผนปรับปรุงเพื่อลดความซ้ำซ้อน เพิ่มความสม่ำเสมอ และยกระดับมาตรฐานโค้ด
todos:
  - id: a6-tenant
    content: ตรวจสอบและแก้ไข Tenant Middleware ที่ไม่ได้ mount ใน main.py
    status: completed
  - id: a4-config
    content: รวม config source ให้เหลือแหล่งเดียว (Pydantic settings) ลบ load_dotenv ซ้ำใน database.py
    status: completed
  - id: a4-ratelimit
    content: เลือก rate limiting ระบบเดียว ลบตัวที่ซ้ำซ้อน
    status: completed
  - id: a1-layer
    content: "แก้ layer violation: route เรียก repository โดยตรง, service import จาก controller"
    status: completed
  - id: a2-router
    content: ทำให้ router pattern สม่ำเสมอ (route -> service, controller เฉพาะ orchestration ซับซ้อน)
    status: completed
  - id: a3-prefix
    content: แยก prefix /api/v1/ai-models ที่ซ้ำกันสอง router
    status: completed
  - id: a5-naming
    content: Rename schema files ให้เป็น *_schema.py สม่ำเสมอ
    status: completed
  - id: b1-utils
    content: รวม image-quality.utils.ts และ reset-password ที่ซ้ำสองที่
    status: completed
  - id: b4-crossfeat
    content: ย้าย shared components ออกจาก features/super-admin ไป shared/
    status: completed
  - id: b2-destroy
    content: Migrate จาก BaseComponent ไปใช้ takeUntilDestroyed()
    status: completed
  - id: b3-signals
    content: ค่อยๆ migrate BehaviorSubject ไปเป็น signal() ให้สม่ำเสมอ
    status: completed
  - id: c1-ai-config
    content: รวม AI Service config ให้อ่านจาก config.py ที่เดียว
    status: completed
  - id: c2-ai-router
    content: แยก AI Service routes ออกจาก main.py เป็น router files
    status: completed
  - id: c3-ai-schema
    content: สร้าง base response schema สำหรับ AI detection endpoints
    status: completed
  - id: d1-compose
    content: Sync เอกสาร Docker กับ compose files จริง
    status: completed
  - id: d2-rootpkg
    content: ตรวจสอบและจัดการ root package.json
    status: completed
isProject: false
---

# แผนปรับปรุงโครงสร้างและคุณภาพโค้ด IVAP

## สถานะปัจจุบัน (ภาพรวม)

```mermaid
graph TB
  subgraph root [Project Root]
    DC[docker-compose files x7]
    ENV[.env examples]
    DOCS[docs/ 12 files]
    SCRIPTS[scripts/]
  end
  subgraph backend [IVAP_SERVICE - FastAPI]
    ROUTES[routes/ ~20 files]
    CTRL[controllers/ ~15 files]
    SVC[services/ ~60 files]
    REPO[repositories/ ~28 files]
    MODELS[models/ ORM]
    SCHEMAS[schemas/ ~59 files]
    MW[middlewares/]
    CONFIG[config/]
  end
  subgraph frontend [IVAP_WEB - Angular 20]
    CORE[core/ services,guards,utils]
    FEAT[features/ auth,portal,super-admin]
    SHARED[shared/ components,pipes,directives]
  end
  subgraph ai [IVAP_AI_SERVICE]
    MAIN_AI[main.py - all routes]
    SVC_AI[face/ppe/smoke services]
    CFG_AI[config.py]
  end
  root --> backend
  root --> frontend
  root --> ai
```

---

## A. Backend (IVAP_SERVICE) - 6 ประเด็นหลัก

### A1. Layer Violation: Route เรียก Repository โดยตรง

**ปัญหา:** บาง route เรียก repository โดยตรง ข้าม service layer เช่น `admin_routes.py` ใช้ `GuestRepository()` ตรง, และบาง service import จาก controller (ผิดทิศ dependency)

**แนวทาง:**
- สร้าง service method ครอบ repository call ที่ถูกเรียกจาก route โดยตรง
- ลบ import จาก controller ใน service layer
- ยึดทิศทาง: `Route -> Service -> Repository` เสมอ

### A2. Router กระจายระหว่าง routes/ กับ controllers/

**ปัญหา:** รูปแบบ 3 แบบปนกัน:
1. Route file สร้าง `APIRouter` + เรียก controller function
2. Route file re-export router จาก controller โดยตรง (เช่น `notification_routes.py`)
3. Controller ถูก register ตรงใน `api_router_registration.py` (เช่น `mfa_controller`)

**แนวทาง:** เลือกรูปแบบเดียว — แนะนำให้ **route files เป็น thin layer** ที่ define endpoint + delegate ไปยัง service ตรง (ไม่ผ่าน controller) สำหรับกรณีง่าย, ใช้ controller เฉพาะเมื่อต้อง orchestrate หลาย service

### A3. Prefix /api/v1/ai-models ซ้ำสอง router

**ปัญหา:** `ai_models_routes` และ `ai_model_registry_routes` ใช้ prefix เดียวกัน `/api/v1/ai-models` แต่ tag ต่างกัน — เสี่ยง path ชนกัน

**แนวทาง:** แยก prefix ให้ชัด เช่น `/api/v1/ai-models` vs `/api/v1/ai-model-registry`

### A4. Config ซ้ำซ้อนหลายแหล่ง

**ปัญหา:**
- `settings.py` (Pydantic BaseSettings) เป็นแหล่งหลัก แต่ `database.py` ยังใช้ `load_dotenv()` + `os.getenv("DATABASE_URL")` แยกต่างหาก
- Rate limiting มี 3 ระบบ: SlowAPI, `RateLimitMiddleware`, `rate_limiting.py`, `enhanced_rate_limiting.py` — ไม่ชัดว่าตัวไหน active

**แนวทาง:**
- ให้ `database.py` อ่าน config จาก `settings` instance เดียว ลบ `load_dotenv` ซ้ำ
- เลือก rate limiting ระบบเดียว (แนะนำ SlowAPI + middleware ตัวเดียว) ลบตัวที่ไม่ใช้

### A5. Naming ไม่สม่ำเสมอใน schemas/

**ปัญหา:** ส่วนใหญ่ชื่อ `*_schema.py` แต่มี `shift.py`, `role.py`, `device.py` (ไม่มี suffix), `alert_schemas.py` (พหูพจน์)

**แนวทาง:** rename ให้เป็น `*_schema.py` ทั้งหมด + update import ที่เกี่ยวข้อง

### A6. Tenant Middleware ไม่ได้ mount

**ปัญหา:** `TenantMiddleware` มีไฟล์ `tenant_middleware.py` แต่ไม่ถูก `app.add_middleware()` ใน `main.py` ทำให้ `tenant_context` / `member_context` อาจไม่ถูก set → `get_db()` ที่พยายามอ่าน context อาจไม่ทำงานตามที่ออกแบบ multi-tenant

**แนวทาง:** ตรวจสอบว่า tenant context ถูก set ผ่านทางอื่น (middleware อื่น / guard) หรือต้อง mount `TenantMiddleware` เพิ่ม

---

## B. Frontend (IVAP_WEB) - 4 ประเด็นหลัก

### B1. Utility ซ้ำสองที่

**ปัญหา:**
- `image-quality.utils.ts` อยู่ทั้ง `core/utils/` และ `shared/utils/` — ทั้งคู่มี `calculateBrightness`
- `reset-password` component อยู่ทั้ง `features/auth/` และ `shared/components/`

**แนวทาง:**
- รวม `image-quality.utils.ts` ไว้ที่เดียว (`shared/utils/`) ให้ `core/` re-export หรือ import จาก shared
- ตรวจ `reset-password` ว่า shared version ยังถูกใช้หรือเป็น leftover — ลบตัวที่ไม่ใช้

### B2. BaseComponent ใช้ไม่สม่ำเสมอ

**ปัญหา:** มี `BaseComponent` (abstract class จัดการ `destroy$` / subscription cleanup) แต่ใช้เฉพาะบาง component, ที่เหลือจัดการ subscription เอง

**แนวทาง:** เนื่องจาก Angular 20 มี `DestroyRef` + `takeUntilDestroyed()` ในตัว — แนะนำ migrate ไปใช้ `takeUntilDestroyed()` แทน `BaseComponent` ทั้งหมด เพื่อลด boilerplate และไม่ต้อง extend class

### B3. State Management ผสมระหว่าง Signals กับ BehaviorSubject

**ปัญหา:** `AuthService` ใช้ `signal()` แต่ service อื่นยังใช้ `BehaviorSubject` — ไม่มีแนวทางชัดเจน

**แนวทาง:** ทำ migration plan ค่อยๆ ย้าย `BehaviorSubject` ไปเป็น `signal()` ในส่วนที่เป็น state (ไม่ใช่ stream) เพื่อความสม่ำเสมอกับ Angular signals API

### B4. Cross-feature Dependency (Portal ↔ Super-admin)

**ปัญหา:** Portal import component จาก `features/super-admin/` (เช่น audit-logs, system-settings) — ทำให้ feature boundaries ไม่ชัด

**แนวทาง:** ย้าย shared components (audit-logs, system-settings) ไปอยู่ `shared/components/` แล้วให้ทั้งสอง feature import จาก shared

---

## C. AI Service (IVAP_AI_SERVICE) - 3 ประเด็นหลัก

### C1. Config ซ้ำระหว่าง config.py กับ service files

**ปัญหา:** `PPE_MODEL_PATH`, `SMOKE_MODEL_PATH`, thresholds อ่านจาก `os.environ` ทั้งใน `config.py` และใน `ppe_service.py` / `smoke_service.py` — สองแหล่งความจริง

**แนวทาง:** ให้ service อ่าน config จาก `config.py` เพียงแห่งเดียว — import `config.PPE_MODEL_PATH` แทนที่จะ `os.getenv()` ซ้ำ

### C2. ทุก Route อยู่ใน main.py

**ปัญหา:** endpoints ทั้งหมดอยู่ใน `main.py` ไฟล์เดียว — ยังพอรับได้ (microservice เล็ก) แต่เมื่อเพิ่ม endpoint จะยาวขึ้น

**แนวทาง:** แยก router ตาม domain — `routers/face_router.py`, `routers/ppe_router.py`, `routers/smoke_router.py` แล้ว `main.py` include router

### C3. Response Schema ไม่สม่ำเสมอ

**ปัญหา:** PPE ใช้ `model_type: "mock"/"trained"`, Smoke ใช้ `model_available: bool` — แนวคิดเดียวกันแต่ชื่อฟิลด์ต่าง

**แนวทาง:** สร้าง base response schema ที่มี `model_status` field เดียวกัน ใช้ทั้ง PPE และ Smoke

---

## D. Root / Infrastructure - 2 ประเด็น

### D1. Docker Compose ซ้ำซ้อน

**ปัญหา:** มี 7 compose files + `compose/stack/` ที่เป็นชิ้นส่วนแยก, เอกสารบอกว่าใช้ `include` จาก `compose/stack/` แต่ `docker-compose.yml` จริงกำหนด service ทั้งหมดในไฟล์เดียว

**แนวทาง:** sync เอกสาร (`DOCKER_WORKFLOWS.md`) กับ compose files จริง; ลบ compose files ที่ไม่ใช้หรือรวมเป็น override ที่ชัดเจน

### D2. Root package.json ที่ไม่ชัดเจน

**ปัญหา:** มี `package.json` ที่ root มี dependencies (`jspdf`, `xlsx`) ซึ่งน่าจะเป็นของ frontend — สร้างความสับสนกับ `IVAP_WEB/package.json`

**แนวทาง:** ตรวจว่า root `package.json` ยังจำเป็นหรือควรย้าย dependency ไป `IVAP_WEB/package.json`

---

## ลำดับความสำคัญที่แนะนำ

- **สูง (ส่งผลต่อความถูกต้อง):** A6 (Tenant middleware), A4 (Config ซ้ำ), C1 (AI config ซ้ำ)
- **กลาง (ส่งผลต่อ maintainability):** A1 (Layer violation), A2 (Router pattern), B1 (Utils ซ้ำ), B4 (Cross-feature deps)
- **ต่ำ (ส่งผลต่อ consistency):** A3, A5, B2, B3, C2, C3, D1, D2
