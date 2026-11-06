---
name: IVAP Structure Improvement
overview: วิเคราะห์โครงสร้าง IVAP monorepo ทั้ง 3 services (Backend FastAPI, Frontend Angular, AI Microservice) พบปัญหาความซ้ำซ้อน ความไม่สม่ำเสมอ และจุดเสี่ยงหลายประเด็น พร้อมแผนปรับปรุงจัดลำดับตามความสำคัญ
todos:
  - id: phase1-celery-fix
    content: "Phase 1: แก้ Celery import bug + autodiscover"
    status: completed
  - id: phase1-compose-cleanup
    content: "Phase 1: ลบ/รวม docker-compose files ที่ซ้ำ"
    status: completed
  - id: phase1-ai-service-fix
    content: "Phase 1: แก้ readiness check + API key enforcement ใน AI Service"
    status: completed
  - id: phase2-ai-abstraction
    content: "Phase 2: สร้าง AIInferenceClient abstraction"
    status: completed
  - id: phase2-notification-merge
    content: "Phase 2: รวม notification system"
    status: completed
  - id: phase2-frontend-http
    content: "Phase 2: มาตรฐาน HTTP call ใน frontend"
    status: completed
  - id: phase2-split-routes-fe
    content: "Phase 2: แยก app.routes.ts เป็น feature route files"
    status: completed
  - id: phase3-backend-structure
    content: "Phase 3: จัดกลุ่ม routes + กำหนด layering มาตรฐาน"
    status: completed
  - id: phase3-dead-code
    content: "Phase 3: ลบ dead code (guards, deprecated, env files ซ้ำ)"
    status: completed
  - id: phase4-testing
    content: "Phase 4: เพิ่ม unit tests (Frontend + AI Service)"
    status: completed
isProject: false
---

# IVAP Project Structure Analysis and Improvement Plan

## สถาปัตยกรรมปัจจุบัน

```mermaid
graph TB
    subgraph compose [Docker Compose Stack]
        DB[PostgreSQL pgvector]
        Redis[Redis]
        API[IVAP_SERVICE - FastAPI]
        AI[IVAP_AI_SERVICE - FastAPI]
        Worker[Celery Worker]
        Beat[Celery Beat]
        Web[IVAP_WEB - Angular]
    end
    
    Web -->|port 80| API
    API -->|port 5000| AI
    API --> DB
    API --> Redis
    Worker --> Redis
    Worker --> DB
    Beat --> Redis
    AI -->|"read-only mount"| Models["IVAP_SERVICE/models/"]
```

---

## A. ปัญหาที่พบ - IVAP_SERVICE (Backend)

### A1. Layering ไม่สม่ำเสมอ (สำคัญมาก)

บาง route เรียก controller แล้วค่อยไป service, บางส่วนข้าม controller ไปเรียก service ตรง ทำให้ไม่มีจุดตัดเดียว (single point) สำหรับ cross-cutting concerns

```mermaid
graph LR
    R1[Route A] --> C[Controller] --> S[Service] --> Repo[Repository]
    R2[Route B] --> S
    R3[Route C] --> Repo
```

**แนวทาง:** กำหนดมาตรฐานว่า Route -> Service -> Repository เสมอ (controller layer เป็น optional สำหรับ orchestration ที่ซับซ้อน) แล้วค่อย ๆ refactor route ที่เรียก repository ตรงให้ผ่าน service

### A2. ระบบคู่ขนาน (Duplicate Systems) (สำคัญมาก)

พบ feature ที่มีสองระบบคู่กันโดยไม่มีแผน migration ชัดเจน:

| คู่ที่ซ้ำ | ไฟล์ | ปัญหา |
|-----------|------|--------|
| Notification | `notification_service.py` + `notification_enhanced_service.py` + model แยก 2 ชุด | สอง system คู่ขนาน ไม่รวมกัน |
| Metrics | `metrics_routes` + `enhanced_metrics_routes` | endpoint ซ้ำซ้อน |
| Visitor | `visitor_routes` + `visitor_extended_routes` | logic คล้ายกัน |
| Analytics prefix | ทั้ง `analytics_config_routes` และ `analytics_routes` ใช้ prefix `/api/v1/analytics` | เสี่ยง path ชนกัน |
| AI Models | `ai_model_registry_routes` + `ai_models_routes` ใช้ prefix `/api/v1/ai-models` | เสี่ยง path ชนกัน |

**แนวทาง:** วางแผน deprecation ระบบเก่า -> merge เข้าระบบใหม่ทีละโดเมน เริ่มจาก Notification (ผลกระทบน้อยสุด)

### A3. Celery Tasks มี Bug (สำคัญ - แก้ก่อน)

- [`src/tasks/ai_tasks.py`](IVAP_SERVICE/src/tasks/ai_tasks.py) import `from .celery_config import celery_app` แต่ไม่มีไฟล์ `celery_config.py` ในโฟลเดอร์ `tasks/` -- **import จะ error**
- `data_retention_service` มี `@celery_app.task` แต่ไม่อยู่ใน `autodiscover_tasks` ของ [`celery_config.py`](IVAP_SERVICE/src/config/celery_config.py) -- task จะไม่ถูกโหลด

**แนวทาง:** แก้ import path ใน `ai_tasks.py` ให้ชี้ `src.config.celery_config` และเพิ่ม `data_retention_service` ใน autodiscover

### A4. AI/ML Code ซ้ำกับ AI Microservice (สำคัญ)

ทั้ง `IVAP_SERVICE` และ `IVAP_AI_SERVICE` มี logic เดียวกัน (Face InsightFace, PPE YOLO, Smoke/Fire YOLO) แต่ main API ยังรัน in-process เกือบทั้งหมด -- มีเพียง smoke/fire ที่สามารถ opt-in ไปใช้ microservice ผ่าน `REMOTE_SMOKE_INFERENCE`

```mermaid
graph LR
    subgraph mainAPI [IVAP_SERVICE]
        FaceLocal[Face - InsightFace]
        PPELocal[PPE - YOLO]
        SmokeLocal[Smoke - YOLO]
    end
    subgraph aiService [IVAP_AI_SERVICE]
        FaceRemote[Face - InsightFace]
        PPERemote[PPE - YOLO]
        SmokeRemote[Smoke - YOLO]
    end
    SmokeLocal -.->|"opt-in REMOTE_SMOKE_INFERENCE"| SmokeRemote
    FaceLocal -.->|"ยังไม่เชื่อม"| FaceRemote
    PPELocal -.->|"ยังไม่เชื่อม"| PPERemote
```

**แนวทาง:** 
- สร้าง abstraction layer ใน `IVAP_SERVICE` (เช่น `AIInferenceClient`) ที่สลับ local/remote ได้ตาม config
- ทำ `REMOTE_FACE_INFERENCE`, `REMOTE_PPE_INFERENCE` คล้ายกับ smoke/fire
- ลด code ซ้ำโดยให้ business logic อยู่ที่ main API แต่ inference ถูก offload ไป microservice ตาม config

### A5. Route files จำนวนมาก (~66 ไฟล์)

ไม่ผิดในตัวเอง แต่ไม่มีการจัดกลุ่มเป็น sub-package ทำให้โฟลเดอร์ `routes/` แบนราบ

**แนวทาง:** จัดกลุ่มเป็น sub-package เช่น `routes/access/`, `routes/hr/`, `routes/ai/`, `routes/safety/` แล้วแต่ละกลุ่มมี `__init__.py` export router

---

## B. ปัญหาที่พบ - IVAP_WEB (Frontend)

### B1. `app.routes.ts` ใหญ่เกินไป (สำคัญมาก)

route ทุกหน้ารวมอยู่ในไฟล์เดียว -- ยากต่อการดูแลและแบ่งทีม

**แนวทาง:** แยกเป็น route files ต่อ feature group แล้ว lazy load ผ่าน `loadChildren`:
- `portal/portal.routes.ts` -> `company-management.routes.ts`, `access-control.routes.ts`, `visitor.routes.ts`, ...
- `super-admin/super-admin.routes.ts`
- `public/public.routes.ts`

### B2. สองรูปแบบ HTTP Call (สำคัญ)

บาง service ใช้ `ApiService` (wrapper), บางตัวใช้ `HttpClient` ตรง -- ทำให้ header, error handling, base URL ไม่สม่ำเสมอ

**แนวทาง:** กำหนดมาตรฐานใช้ `ApiService` เสมอ แล้ว refactor service ที่ใช้ `HttpClient` ตรงให้ผ่าน `ApiService`

### B3. Guards ไม่ได้ใช้งาน

- `permissionGuard` ถูก import แต่ comment ไว้
- `companyAdminGuard` import แต่ไม่ได้ผูกกับ route ใดเลย

**แนวทาง:** ตัดสินใจว่าจะใช้ permission-based routing หรือไม่ ถ้าใช้ให้ผูก guard เข้า route ถ้าไม่ใช้ให้ลบ dead code

### B4. Demo Routes อยู่ใน Production Path

`DEMO_ROUTES` ถูก spread เข้า portal children -- ใน production build ยังสามารถเข้าถึงหน้า demo ได้

**แนวทาง:** ใช้ environment flag กัน demo routes ไม่ให้ลงทะเบียนใน production หรือแยกเป็น feature flag

### B5. ไม่มี Unit Tests

ไม่พบ `*.spec.ts` ใด ๆ ใน `IVAP_WEB` -- ไม่มี testing framework ใน dependencies

**แนวทาง:** ตั้ง Jest/Vitest พร้อม test อย่างน้อย critical services (AuthService, ApiService) และ guards

---

## C. ปัญหาที่พบ - IVAP_AI_SERVICE

### C1. `/ready` ไม่เช็คสถานะโมเดลจริง

`is_ready()` return `True` เสมอ -- healthcheck ใน Docker compose อาจ pass ทั้งที่โมเดลยังไม่โหลด

**แนวทาง:** เปลี่ยน readiness ให้ตรวจสอบว่า model files อยู่จริง + โหลดได้

### C2. API Key ประกาศแต่ไม่ enforce

`AI_SERVICE_API_KEY` อยู่ใน config แต่ไม่มี middleware ตรวจ -- microservice เปิดรับทุก request

**แนวทาง:** เพิ่ม middleware ตรวจ API key สำหรับ /detect/* endpoints

### C3. ไม่มี Tests

**แนวทาง:** เพิ่ม pytest อย่างน้อย smoke test สำหรับ health/ready endpoints

---

## D. ปัญหาที่พบ - Infrastructure (Docker/Config)

### D1. Docker Compose Files ซ้ำซ้อน (7+ ไฟล์)

| ไฟล์ | สถานะ |
|------|--------|
| `docker-compose.yml` | หลัก dev |
| `docker-compose.api-dev.yml` | override dev |
| `docker-compose.prod.yml` | production |
| `docker-compose.prod.gpu.yml` | GPU override |
| `docker-compose.slim.yml` | slim override |
| `docker-compose.db-only.yml` | เฉพาะ DB |
| `docker-compose.database.yml` | เฉพาะ DB (ซ้ำ!) |
| `docker-compose.db.yml` | deprecated |
| `docker-compose.external-db.yml` | external DB |
| `compose/stack/ai-engine.yml` | AI engine แยก |

`docker-compose.db-only.yml` กับ `docker-compose.database.yml` ทำงานเดียวกัน; `docker-compose.db.yml` marked deprecated แต่ยังอยู่

**แนวทาง:** ลบ `docker-compose.db.yml` (deprecated), รวม `db-only` กับ `database` เป็นไฟล์เดียว

### D2. Env Files ซ้ำซ้อน

`.env.local.example`, `.env.prod.example`, `.env.external-db.example`, `IVAP_SERVICE.env`, `IVAP_SERVICE/env.example` -- 5 แหล่งตัวแปรที่ทับซ้อนกัน

**แนวทาง:** เหลือ `.env.local.example` + `.env.prod.example` เป็นหลัก ลบ/merge ที่เหลือ และเอกสารชี้ชัดว่าใช้ไฟล์ไหน

---

## E. ลำดับความสำคัญในการปรับปรุง

### Phase 1 -- Quick Wins (แก้ bug + ลด risk)
1. แก้ Celery import bug ใน `ai_tasks.py`
2. เพิ่ม `data_retention_service` ใน autodiscover
3. ลบ deprecated `docker-compose.db.yml`
4. รวม `db-only`/`database` compose files
5. แก้ AI Service readiness check
6. เพิ่ม API key middleware ใน AI Service

### Phase 2 -- ลดความซ้ำซ้อน
7. สร้าง `AIInferenceClient` abstraction ใน backend สำหรับ local/remote inference
8. รวม notification system (deprecate ตัวเก่า)
9. กำหนดมาตรฐาน HTTP call ใน frontend (ใช้ `ApiService` เสมอ)
10. แยก `app.routes.ts` เป็น feature route files

### Phase 3 -- ปรับโครงสร้าง
11. จัดกลุ่ม route files ใน backend เป็น sub-packages
12. กำหนด layering มาตรฐาน (Route -> Service -> Repository)
13. ลบ dead code (unused guards, deprecated components)
14. แยก demo routes ออกจาก production
15. รวม/ลบ env files ที่ซ้ำ

### Phase 4 -- คุณภาพ
16. เพิ่ม unit tests สำหรับ critical paths ใน frontend
17. เพิ่ม tests ใน AI Service
18. รวม visitor routes (visitor + visitor_extended)
19. รวม metrics routes (metrics + enhanced_metrics)
