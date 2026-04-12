# โครงสร้างโฟลเดอร์ Repository (ภาพรวม)

รากโปรเจ็กต์รวม stack เต็ม — อ้างอิงคู่กับ `README.md` และ Compose

---

## 1. ไฟล์ Compose หลัก

| ไฟล์ | หน้าที่ |
|------|--------|
| `docker-compose.yml` | Full stack + GPU worker + training-worker + Prometheus + Grafana |
| `docker-compose.worker-cpu.yml` | Override worker เป็น CPU (`Dockerfile.worker.cpu`, `WORKER_DEVICE=cpu`) |
| `prometheus/prometheus.yml` | กำหนด scrape targets |

---

## 2. `frontend/`

| รายการ | หมายเหตุ |
|--------|----------|
| `Dockerfile` | build Angular + Nginx |
| `nginx.conf` | SPA + proxy API/WS |
| `.postcssrc.json` | Tailwind v4 PostCSS |
| `src/app/` | แอปหลัก (core, layouts, features, shared) |
| `src/tailwind.css` | `@import "tailwindcss"` |
| `src/assets/i18n/` | `en.json`, `th.json` |

---

## 3. `backend/`

| รายการ | หมายเหตุ |
|--------|----------|
| `app/main.py` | FastAPI entry, lifespan, health, metrics |
| `app/api/v1/` | router รวม + `endpoints/*.py` |
| `app/services/` | ธุรกิจ, redis, event_consumer, embedding, ai_studio, … |
| `app/models/` | SQLAlchemy ORM |
| `app/schemas/` | Pydantic |
| `app/middlewares/` | logging, security, request id, … |
| `alembic/` | migration |
| `scripts/` | seed, seed_mockup, seed_algorithms |
| `tests/` | pytest |
| `worker/` | inference + training + `pipeline_runner`, `face_matcher`, `models/` |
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
