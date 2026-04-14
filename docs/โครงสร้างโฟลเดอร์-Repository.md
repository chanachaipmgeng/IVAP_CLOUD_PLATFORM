# โครงสร้างโฟลเดอร์ Repository (ภาพรวม)

รากโปรเจ็กต์รวม stack เต็ม — อ้างอิงคู่กับ `README.md` และ Compose

---

## 1. ไฟล์ Compose และ Infrastructure

| ไฟล์ | หน้าที่ |
|------|--------|
| `docker-compose.yml` | Full stack + GPU worker + training-worker + healthchecks + env var secrets |
| `docker-compose.worker-cpu.yml` | Override **worker + training-worker** เป็น CPU |
| `.env.example` | ตัวอย่าง environment variables สำหรับ production |
| `.github/workflows/ci.yml` | CI pipeline: lint → test → build Docker images |
| `scripts/backup.sh` | Backup database + media volumes |
| `scripts/restore.sh` | Restore from backup |
| `prometheus/prometheus.yml` | กำหนด scrape targets |

---

## 2. `frontend/`

| รายการ | หมายเหตุ |
|--------|----------|
| `Dockerfile` | build Angular + Nginx |
| `nginx.conf` | SPA + proxy API/WS |
| `.postcssrc.json` | Tailwind v4 PostCSS |
| `src/app/` | แอปหลัก (core, layouts, features, shared) — superadmin: `audit-logs/`, `feature-flags/`; settings: `api-key-created-dialog` |
| `src/tailwind.css` | `@import "tailwindcss"` |
| `src/assets/i18n/` | `en.json`, `th.json` |

---

## 3. `backend/`

| รายการ | หมายเหตุ |
|--------|----------|
| `app/main.py` | FastAPI entry, lifespan, health, metrics |
| `app/api/v1/` | router รวม + `endpoints/*.py` (15 routers) |
| `app/services/` | ธุรกิจ 20+ modules (redis, event_consumer, embedding, ai_studio, audit, api_key, …) |
| `app/models/` | SQLAlchemy ORM |
| `app/schemas/` | Pydantic |
| `app/middlewares/` | logging, security, request id, … |
| `alembic/` | migration |
| `scripts/` | seed, seed_mockup, seed_algorithms |
| `tests/` | pytest (**108** tests, หลายไฟล์ `test_*.py`) |
| `worker/` | inference + training + `pipeline_runner` (รวม **`protocol=browser`** ingest loop), `face_matcher`, `app.utils.browser_feed` (import จาก worker) |
| `models/` (ราก repo) | น้ำหนัก `.pt` — mount เข้า worker เป็น **`/app/models_store`**; seed mockup ลงทะเบียนเฉพาะไฟล์ที่มีจริง |
| `Dockerfile` | API image |
| `Dockerfile.worker` / `Dockerfile.worker.cpu` | Worker images |
| `requirements*.txt` | แยก API vs worker GPU/CPU |

---

## 4. `docs/` (ภาษาไทย)

ดัชนีทั้งหมด: [README.md](./README.md)

---

## 5. `.cursor/rules/`

กฎสำหรับ AI/IDE — สรุป convention โปรเจ็กต์ (overview, backend, frontend, worker, API, DB, testing)

เอกสารที่เกี่ยวข้อง: [สถาปัตยกรรมระบบ.md](./สถาปัตยกรรมระบบ.md)
