# AGENTS.md

## Agent Skills (auto-load)

Project skills live under `.cursor/skills/`. **Read matching `SKILL.md` files at task start** — the user does not need to type `/skill-name`. Routing table: `.cursor/rules/agent-skills.mdc` (always applied).

ถ้าจะส่งเรื่องราว/สกิลไป AI Portfolio ให้อ่าน `docs/PORTFOLIO_HANDOFF.md`

| Skill | Path |
|-------|------|
| Full-stack (API + worker + Angular) | `.cursor/skills/ivap-full-stack/SKILL.md` |
| Enterprise conventions (flags, adapters, migrations) | `.cursor/skills/enterprise-platform/SKILL.md` |
| GPU training failures / resume | `.cursor/skills/ai-studio-gpu-training/SKILL.md` |

### HTML hubs (เปิดในเบราว์เซอร์)

| Hub | Path | ใช้เมื่อ |
|-----|------|----------|
| **Screen Guide** | `docs/screen-guide/ivap-screen-guide.html` | **คู่มือ HTML หลัก** — walkthrough ทุกหน้า (54 รายการใน `PAGES`) + hierarchy parent/child + กรอง role + แคป light/content-only |
| **Product Hub** | `docs/product-hub/ivap-product-overview.html` | Overview, Architecture, Tech Stack, **หน้าจอทั้งระบบ (~50 รายการใน `SCREENS`)** + snapshot + hover (purpose/usage) |
| **Plan Hub** | `docs/plan-hub/ivap-plan-kanban.html` | Kanban งาน go-live / แผนพัฒนา (localStorage) |

| สิ่งที่ | Path |
|--------|------|
| คู่มือ Screen Guide | `docs/screen-guide/README.md` |
| **Refresh Screen Guide** | `.\scripts\refresh-screen-guide.ps1 -Light` → แคป + `build-html.mjs` + `verify-shots.mjs` |
| คู่มือ Product Hub | `docs/product-hub/README.md` |
| **แคป snapshot อัตโนมัติ** | `.\scripts\capture-product-hub-screenshots.ps1` → `docs/product-hub/screenshots/{id}.png` · ค่าเริ่มต้น: **content only** (`#main-content`, ไม่มี sidebar/header) · `-Light` / `-FullChrome` · ดู `docs/product-hub/README.md` |
| Cursor rule Product Hub | `.cursor/rules/product-hub.mdc` |
| คู่มือ Plan Hub | `docs/plan-hub/README.md` |

### SaaS PPE Go-live (ลูกค้าแรก — ประเทศไทย)

| สิ่งที่ | Path |
|--------|------|
| **งานที่ยังไม่ทำ (แหล่งความจริง)** | `docs/สถานะงานที่เหลือ.md` |
| Ops checklist (deploy/smoke บน prod) | `docs/ops-go-live-checklist.md` |
| แผนเทรนโมเดล (ขั้น 0–5) | `docs/แนวทางเทรนโมเดล-SaaS-PPE.md` |
| Cursor rule (go-live context) | `.cursor/rules/saas-ppe-go-live.mdc` |
| Bootstrap น้ำหนัก PPE | `scripts/bootstrap-ppe-models.ps1` → `backend/scripts/bootstrap_ppe_models.py` |
| Smoke go-live | `docker compose exec api python -m scripts.smoke_go_live --ppe-flow` |

- **แผนงานใหม่/งานเสร็จ** → อัปเดต `docs/plan-hub/kanban-data.json` ใน Plan Kanban และเปลี่ยนค่า `_version` ให้เป็น timestamp ปัจจุบัน (`Date.now()`) เพื่อบังคับอัปเดตหน้า UI อัตโนมัติ · sync ตารางใน `docs/สถานะงานที่เหลือ.md`
- **หน้าจอ/route ใหม่** → อัปเดต `SCREENS` ใน Product Hub + `PAGES` ใน Screen Guide + รัน `.\scripts\refresh-screen-guide.ps1 -Light`  
- อย่าแยกคำอธิบายหน้าจอหลายที่ — `SCREENS` เป็นแหล่งความจริงสำหรับสรุป; Screen Guide เป็น walkthrough

For **cameras ↔ pipelines UX** (ROI on pipelines only, bulk/duplicate/export), see Thai doc **`docs/ไปป์ไลน์-UX-และ-ROI.md`** and checklists in `ivap-full-stack/SKILL.md`.

For **Live / pipeline start-stop / event ingest stability** (`starting`/`stopping` + worker ack, health `BYPASS_CACHE`, Redis Stream + XAUTOCLAIM, stream fanout, Command Center player caps), see **`ivap-full-stack/SKILL.md` §4 + §5.6** and rules [[ai-worker]] · [[python-backend]] · [[angular-frontend]].

For **inference performance** (shared model cache, NVDEC default, InsightFace/YOLO via Triton, browser-start UX), see **`ivap-full-stack/SKILL.md` §5.7**, rule [[ai-worker]], and `triton/model_repository/README.md`.

For **Command Center Map \| Wall hub** (`/app/command-center/map` · `/wall`; Playback stays at `/app/live/playback`), see **`ivap-full-stack/SKILL.md` §2** and `docs/screens/command-center.md`.

For **enterprise schema migration + RBAC Phases 6–10** (JWT `permissions[]`, saved views, retention), see **`docs/enterprise-schema-migration.md`** and **`docs/สถานะงานที่เหลือ.md`**.

For **Data Integration** (outbound webhooks/Kafka, multipart/S3 media, delivery logs), see **`docs/data-integration-blueprint.md`** and the Data integration checklist in **`ivap-full-stack/SKILL.md`**.

For **tenant UI chrome** (M3 **`.ivap-app-shell`**, `.ivap-panel`, **`APP_M3_DIALOG_DEFAULTS`** / **`APP_M3_SNACKBAR_DEFAULTS`** / **`APP_M3_TOASTR_DEFAULTS`**, dialog **`ivap-m3-native`** host, cancel **`mat-stroked-button`**, no **`cyber-border`** in app shell, hybrid motion **`html.ivap-brand-motion`** + **`brand-motion.scss`**, toolbars, `app-view-toggle`, **`app-ivap-paginator`**, **`app-statistics-card`**, filter fields via **`IvapFormFieldDirective`** / `ivapField="toolbar"` — not `<app-ivap-form-field>`), see **`docs/frontend-ui-chrome.md`** § M3 component standards + § Hybrid brand motion and **`ivap-full-stack/SKILL.md`** UI chrome checklist.

For **Settings** (child routes `/app/settings/*`, left section rail, `SettingsPageService`), see **`docs/frontend-ui-chrome.md`** § Settings navigation and **Settings shell checklist** in **`ivap-full-stack/SKILL.md`**.

For **tenant form field parity** (camera create = update fields, notifications channel clear, profile **`PUT /users/me`**, location `is_active`, pipeline optional name/tuning), see **`ivap-full-stack/SKILL.md`** §8 and **`docs/frontend-ui-chrome.md`** § Tenant form save.

For **navigation hubs** (Live `/app/live/*`, Cameras, AI Studio, Superadmin ops, shared `ivap-section-rail`, pipeline stream sidebar → Pipelines), see **`docs/frontend-ui-chrome.md`** and **Navigation hubs checklist** in **`ivap-full-stack/SKILL.md`**.

## Cursor Cloud specific instructions

### Services overview

| Service | How to run | Port |
|---------|-----------|------|
| PostgreSQL + pgvector | First time: `cd /workspace && sudo docker compose up -d postgres redis`. Later: `sudo docker compose start postgres redis` (compose project name `workspace`, containers `workspace-postgres-1`, `workspace-redis-1`) | 5432 |
| Redis 7 | Same as Postgres row | 6379 |
| Backend API (FastAPI) | `cd backend && source .venv/bin/activate && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000` | 8000 |
| Frontend (Angular 21) | `cd frontend && npx nx serve frontend --host 0.0.0.0 --port 4200` | 4200 |

### Running services (startup caveats)

- **Docker daemon must be running** before starting PostgreSQL/Redis containers: `sudo dockerd &>/tmp/dockerd.log &` then wait ~3s. (Docker 29 in the Cloud VM uses `fuse-overlayfs` with `"features": {"containerd-snapshotter": false}` in `/etc/docker/daemon.json` — already configured in the snapshot; only recreate that file if the daemon fails to start with a storage-driver error.)
- The backend requires `/app/snapshots`, `/app/clips`, `/app/playground`, and `/app/camera-previews` directories to exist (auto-created from Docker, but in local dev must be created manually): `sudo mkdir -p /app/snapshots /app/clips /app/playground /app/camera-previews && sudo chown -R ubuntu:ubuntu /app`.
- The backend `.env` file is at `backend/.env`. **Do not copy `backend/.env.example` verbatim** — it contains keys the `Settings` model rejects (`extra_forbidden`, e.g. `ENABLE_REFRESH_TOKEN`), which makes uvicorn/alembic fail on startup. Only use keys that exist as fields in `app/core/config.py::Settings` (`DATABASE_URL`, `REDIS_URL`, `SECRET_KEY`, `ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES`, `REFRESH_TOKEN_EXPIRE_DAYS`, `SESSION_IDLE_TIMEOUT_MINUTES`, `SESSION_IDLE_WARNING_LEAD_MINUTES`, `CORS_ORIGINS`, `APP_NAME`, `DEBUG`, ...). For host-run API against compose Postgres, set `DATABASE_URL=postgresql+asyncpg://ai_vision_user:ai_vision_pass@localhost:5432/ai_vision_db` (direct to Postgres, not `@pgbouncer:5432`; runs as owner role so RLS is bypassed — fine for dev).
- **Database migrations**: `cd backend && source .venv/bin/activate && alembic upgrade head`
- **Seed data** (creates test users/companies/cameras): `python -m scripts.seed_mockup && python -m scripts.seed_algorithms`. If migrations already created tables, `seed_mockup` fails on `Base.metadata.create_all` — run the insert-only path (skip `create_all`) or re-seed on an empty DB; algorithms seed has the same pattern.
- **Auth API**: `POST /api/v1/auth/login` expects JSON `{"email":"...","password":"..."}`, not form `username`/`password`.

### Login credentials (mockup data)

| Role | Email | Password |
|------|-------|----------|
| Superadmin | admin@ivap.io | password123 |
| Company Admin | admin@acmemfg.com | password123 |
| Company Admin | admin@visionsec.com | password123 |
| User | user1@acmemfg.com | password123 |

### Testing

- Backend tests: `cd backend && source .venv/bin/activate && pytest -v` (uses SQLite in-memory + FakeRedis, no external deps needed) — ชุดปัจจุบัน **~540+** tests (coverage floor CI = 55%). Dev tooling `ruff` + `pytest-cov` are **not** in `requirements.txt` (installed separately by CI and by the Cloud update script). `tests/test_stream_ping.py::test_stream_ping_unreachable_host` may fail in the Cloud VM: outbound TCP to the RFC-5737 doc IP `192.0.2.1` is accepted by the sandbox network instead of refused, so the ping returns `rtsp_no_response` rather than the expected `tcp_failed` — env/network artifact, not a code regression.
- E2E business flow: `cd frontend && PLAYWRIGHT_BASE_URL=http://127.0.0.1:4250 npx playwright test business-flow` — ต้องรันกับ **dev server** (container :4200 เป็น prod build เก่าจนกว่าจะ rebuild image)
- Backend lint: `cd backend && ruff check app/` · `python scripts/check_tenant_company_id.py`
- Prom rules: `docker run --rm --entrypoint promtool -v "$PWD/prometheus:/prometheus:ro" prom/prometheus:v2.54.1 check rules /prometheus/alert.rules.yml` (do **not** run `ruff check app/` from repo root — Windows reports `E902` because `app/` lives under `backend/`)
- Frontend build check: `cd frontend && npx nx build frontend`
- **SaaS PPE smoke (Docker):** `docker compose exec api python -m scripts.smoke_go_live --url http://localhost:8000 --ppe-flow` — health, platform models, preset+start, stop/restart (ต้อง restart api+worker หลังแก้ preset/worker)
- **Bootstrap models:** `.\scripts\bootstrap-ppe-models.ps1 -CheckOnly` จาก repo root; sync catalog: `docker compose exec api python -m scripts.sync_platform_models`
- Pytest SQLite gotchas: `AuditLog` ใน metadata, `uuid_generate_v4` stub, `get_settings.cache_clear()` หลัง override `MODELS_DIR` — ดู `docs/การแก้ปัญหาเบื้องต้น.md` §8.1
- Cloud VMs may need `python3.12-venv` (`sudo apt-get install -y python3.12-venv`) before `python3 -m venv .venv`.

### Non-obvious gotchas

- **Login มี rate-limit 5/นาที + lockout (ผิด 5 ครั้ง/15 นาที → ล็อก 15 นาที)** — สคริปต์/สโมคที่ login ถี่ ๆ จะโดน 429/403; เว้นจังหวะหรือ reuse token
- **Refresh token ใช้ครั้งเดียว (rotation)** — เก็บตัวใหม่จาก response ทุกครั้ง; ใช้ตัวเก่าซ้ำ = ระบบตีความว่า token ถูกขโมยและเพิกถอนทุก session
- **Prometheus label**: `http_requests_total` ใช้ `status="5xx"` (ไม่ใช่ `status_code=~"5.."`) — validate PromQL ใหม่กับ Prometheus จริงเสมอ
- **Frontend cache interceptor** แคช GET 60s และ auto-evict resource family ตอน mutation — ถ้า mutation ข้าม resource ให้เรียก `evictHttpCache('/api/v1/<resource>')` เอง
- **RLS**: role runtime ต้องไม่เป็น superuser (compose ใช้ `ivap_app`); ตารางใหม่ที่มี `company_id` ต้อง copy policy จาก migration `042_tenant_rls.py`
- **Welcome wizard** เปิดเองใน browser context ใหม่ — automation/แคป screenshot ให้ตั้ง `localStorage.ivap_welcome_seen = '1'` ก่อน
- The AI worker and training worker require GPU/CUDA and are not needed for API+UI development. They are optional services.
- Password hashing calls the `bcrypt` package directly (`app/core/security.py`) — there is **no** `passlib` dependency, so the old "`passlib[bcrypt]` needs `bcrypt<4.1`" constraint no longer applies. `requirements.txt` pins `bcrypt==4.2.1`; bump it like any other pinned dep (run `tests/test_auth*.py` after).
- The frontend uses `npm` (not pnpm/yarn) — confirmed by `package-lock.json` and `packageManager` field.
- Angular 21 uses Zoneless + Signals — all components are standalone with lazy-loaded routes.
- TailwindCSS v4 is configured via `.postcssrc.json` (PostCSS plugin), not a `tailwind.config.js` file.
- Dev frontend (`nx serve frontend`) ใช้ `environment.ts` กับ **`apiUrl: '/api/v1'`** และ **`proxy.conf.json`** (โปร็กซี `/api`, `/snapshots`, `/clips` ไป backend) — รัน API ที่ :8000 คู่กับ :4200; ถ้าไม่ใช้ proxy ให้ตั้ง `apiUrl` ชี้ backend โดยตรงและตั้ง `CORS_ORIGINS` ให้ครบ
- **Frontend Docker image** ต้อง build จาก **repo root** (`docker build -f frontend/Dockerfile -t ivap-frontend .` หรือ `docker compose build frontend`) — context `./frontend` จะพังด้วย `"/frontend/nginx.conf": not found` เพราะ Dockerfile ยัง `COPY docs/` สำหรับ Angular assets `/docs` ด้วย
