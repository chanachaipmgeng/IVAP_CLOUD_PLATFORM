# ดัชนีเอกสาร IVAP

เหลือเฉพาะคู่มือที่ยังอ้างอิงได้ — เอกสารสรุป Phase / รายงานชั่วคราวถูกลบแล้ว

---

## Deploy & Production

| เอกสาร | ใช้ทำอะไร |
|--------|------------|
| [docs/LINUX_SERVER_DEPLOY_STEPS.md](docs/LINUX_SERVER_DEPLOY_STEPS.md) | ติดตั้ง Docker บน Linux และขึ้น stack ครั้งแรก |
| [docs/PRODUCTION_RUNBOOK.md](docs/PRODUCTION_RUNBOOK.md) | คำสั่ง compose, env, โมเดล, rate limit, DB |
| [docs/DOCKER_DEPLOYMENT_GUIDE.md](docs/DOCKER_DEPLOYMENT_GUIDE.md) | คู่มือ Docker แบบละเอียด + troubleshooting |
| [docs/ENV_PROD_SETTINGS_GUIDE.md](docs/ENV_PROD_SETTINGS_GUIDE.md) | ตัวแปร production / `.env.prod` |
| [docs/FRESH_START_DOCKER.md](docs/FRESH_START_DOCKER.md) | รีเซ็ต Docker / volume |
| [docs/DOCKER_WORKFLOWS.md](docs/DOCKER_WORKFLOWS.md) | workflow compose ต่างๆ |
| [docs/GIT_TWO_REPOS_LINUX_DOCKER_DEPLOY.md](docs/GIT_TWO_REPOS_LINUX_DOCKER_DEPLOY.md) | deploy เมื่อแยก repo |

---

## พัฒนา (Dev)

| เอกสาร | ใช้ทำอะไร |
|--------|------------|
| [docs/DEV_GUIDE.md](docs/DEV_GUIDE.md) | คู่มือพัฒนา |
| [IVAP_SERVICE/README.md](IVAP_SERVICE/README.md) | Backend overview + ลิงก์ setup |
| [IVAP_SERVICE/docs/setup/QUICK_START.md](IVAP_SERVICE/docs/setup/QUICK_START.md) | เริ่ม backend เร็ว |
| [IVAP_SERVICE/docs/setup/BACKEND_SETUP_WINDOWS.md](IVAP_SERVICE/docs/setup/BACKEND_SETUP_WINDOWS.md) | ติดตั้งบน Windows |
| [IVAP_WEB/README.md](IVAP_WEB/README.md) | Frontend Angular |
| [docs/PORTAL_AI_DETECTION_PAGES.md](docs/PORTAL_AI_DETECTION_PAGES.md) | หน้า Portal ทดสอบ PPE / ควันไฟ / สูบบุหรี่ / การล้ม + API |
| [docs/TRAINING_DETECTORS_IVAP.md](docs/TRAINING_DETECTORS_IVAP.md) | เตรียมสภาพแวดล้อมและเทรนโมเดลตรวจจับ (fall, smoking, ฯลฯ) |
| [IVAP_AI_SERVICE/README.md](IVAP_AI_SERVICE/README.md) | AI microservice |

---

## Backend — API, PPE, ทดสอบ

| เอกสาร | ใช้ทำอะไร |
|--------|------------|
| [IVAP_SERVICE/docs/api/COMPLETE_API_DOCUMENTATION.md](IVAP_SERVICE/docs/api/COMPLETE_API_DOCUMENTATION.md) | รายการ API |
| [IVAP_SERVICE/docs/USER_GUIDE.md](IVAP_SERVICE/docs/USER_GUIDE.md) | คู่มือผู้ใช้ระบบ |
| [IVAP_SERVICE/docs/PPE_DETECTION_TESTING_GUIDE.md](IVAP_SERVICE/docs/PPE_DETECTION_TESTING_GUIDE.md) | ทดสอบ PPE |
| [IVAP_SERVICE/docs/guides/PPE_DETECTION_USAGE_GUIDE.md](IVAP_SERVICE/docs/guides/PPE_DETECTION_USAGE_GUIDE.md) | การใช้งาน PPE |
| [IVAP_SERVICE/docs/guides/PPE_MODEL_SETUP_GUIDE.md](IVAP_SERVICE/docs/guides/PPE_MODEL_SETUP_GUIDE.md) | ตั้งค่าโมเดล PPE |
| [IVAP_SERVICE/docs/guides/PPE_MODEL_TRAINING_GUIDE.md](IVAP_SERVICE/docs/guides/PPE_MODEL_TRAINING_GUIDE.md) | เทรนโมเดล |
| [IVAP_SERVICE/docs/guides/PPE_TRAINING_TROUBLESHOOTING.md](IVAP_SERVICE/docs/guides/PPE_TRAINING_TROUBLESHOOTING.md) | แก้ปัญหาเทรน |
| [IVAP_SERVICE/docs/RUN_TESTS.md](IVAP_SERVICE/docs/RUN_TESTS.md) | รันเทส |
| [IVAP_SERVICE/docs/HOW_TO_TEST.md](IVAP_SERVICE/docs/HOW_TO_TEST.md) | แนวทางทดสอบ |
| [IVAP_SERVICE/docs/PERFORMANCE_OPTIMIZATION.md](IVAP_SERVICE/docs/PERFORMANCE_OPTIMIZATION.md) | Performance |
| [docs/VIDEO_INGEST_WEBSOCKET_ARCHITECTURE.md](docs/VIDEO_INGEST_WEBSOCKET_ARCHITECTURE.md) | สตรีมวิดีโอ / WebSocket เทียบ HTTP สำหรับ inference จากเบราว์เซอร์ |
| [docs/FEATURE_CATALOG_IVAP_INTEGRATION.md](docs/FEATURE_CATALOG_IVAP_INTEGRATION.md) | แคตตาล็อกฟีเจอร์วิดีโอ → triage, สัญญา API, ข้อมูล, integrate, ops |

---

## อื่นๆ

| เอกสาร | ใช้ทำอะไร |
|--------|------------|
| [docs/INSIGHTFACE_TROUBLESHOOTING.md](docs/INSIGHTFACE_TROUBLESHOOTING.md) | ปัญหา InsightFace |
| [IVAP_SERVICE/docs/setup/LINUX_GPU_SERVICE.md](IVAP_SERVICE/docs/setup/LINUX_GPU_SERVICE.md) | GPU บน Linux |
| [IVAP_SERVICE/docs/setup/ENV_GPU_SETUP.md](IVAP_SERVICE/docs/setup/ENV_GPU_SETUP.md) | ตั้งค่า GPU / env |
| [IVAP_SERVICE/docs/setup/PRODUCTION_DEPLOYMENT_CHECKLIST.md](IVAP_SERVICE/docs/setup/PRODUCTION_DEPLOYMENT_CHECKLIST.md) | Checklist ก่อน production |
| [IVAP_SERVICE/docs/setup/INSTALL_AND_TEST.md](IVAP_SERVICE/docs/setup/INSTALL_AND_TEST.md) | ติดตั้งและทดสอบ |
| [IVAP_SERVICE/docs/guides/MOCK_DATA_GUIDE.md](IVAP_SERVICE/docs/guides/MOCK_DATA_GUIDE.md) | Mock / seed ข้อมูล |
| [IVAP_SERVICE/docs/guides/DATABASE_PERMISSIONS_GUIDE.md](IVAP_SERVICE/docs/guides/DATABASE_PERMISSIONS_GUIDE.md) | สิทธิ์ DB |
| [IVAP_SERVICE/docs/guides/QUERY_OPTIMIZATION_GUIDE.md](IVAP_SERVICE/docs/guides/QUERY_OPTIMIZATION_GUIDE.md) | ปรับ query |
| [IVAP_WEB/docs/COMPONENT_DESIGN_GUIDELINES.md](IVAP_WEB/docs/COMPONENT_DESIGN_GUIDELINES.md) | แนวทาง component |

---

## AI Architecture

| เอกสาร | ใช้ทำอะไร |
|--------|------------|
| [IVAP_AI_SERVICE/README.md](IVAP_AI_SERVICE/README.md) | AI microservice: endpoints, routers, env |

**โครงสร้าง AI ใหม่:**
- **AI Model Registry** (`ai_model_registry` table) — metadata โมเดลทั้งหมด (built-in + custom); seed ตอน startup
- **Camera-Model Assignment** (`camera_model_assignment` table) — ผูกกล้องกับ AI model แบบ many-to-many + override confidence/schedule/zones
- **API:** `/api/v1/ai-model-registry` (CRUD + deploy) + `/api/v1/camera-models` (assignment CRUD)
- **UI:** `/portal/camera-ai-config` (เลือกกล้อง → assign AI models) + `/portal/ai-models` (registry + camera count)
- **Inference path:** ทุก detection endpoint ผ่าน `AIInferenceClient` (สลับ local/remote); ไม่เรียก `AIModelManager` ตรงจาก route

---

## Cursor / กฎ AI

- โฟลเดอร์ **`.cursor/rules/`** — กฎสำหรับ agent:
  - **`ivap-core.mdc`** — โครงสร้างโปรเจกต์ หลักการทั่วไป ภาษา layering (backend/frontend/AI)
  - **`ivap-backend.mdc`** — FastAPI, settings, rate limit, tenant RLS, AI inference + AI Model Registry + Camera-Model Assignment
  - **`docker-ivap.mdc`** — Docker Compose production/dev, env files
  - **`ivap-portal-video-ai.mdc`** — หน้า `/portal/ppe-detection`, `smoke-fire-test`, `smoking-detection-test`

---

## Env Files

| ไฟล์ | ใช้ทำอะไร |
|------|------------|
| `.env.local.example` | ตัวอย่าง env สำหรับ dev — คัดลอกเป็น `.env.local` |
| `.env.prod.example` | ตัวอย่าง env สำหรับ production — คัดลอกเป็น `.env.prod` |
| `IVAP_SERVICE/env.example` | ตัวอย่าง env สำหรับรัน backend นอก Docker |
