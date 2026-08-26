# IVAP — สถานะฟีเจอร์ (สรุป)

> **อัปเดต:** ส.ค. 2569 · เอกสารฉบับเต็ม: [docs/README.md](docs/README.md)

ชุดเอกสารนี้แทนที่ไฟล์ gap analysis / audit เก่า (ลบแล้ว) — ใช้ตารางด้านล่างเป็น snapshot สั้น ๆ เท่านั้น

---

## ✅ ทำแล้ว (ไฮไลต์ล่าสุด)

| พื้นที่ | รายละเอียด |
|--------|-------------|
| **กล้อง** | ตาราง/กริด snapshot (`preview_image_url`), ping RTSP DESCRIBE/HTTP HEAD, `is_active` แยก connectivity, auto-stop pipeline เมื่อแก้ URL, chip → `/app/pipelines?camera_id=` |
| **ไปป์ไลน์** | list `summary`, bulk/duplicate/export CSV **+ Excel**, ROI ใน dialog เท่านั้น, grid live thumb (4/หน้า) — [docs/ไปป์ไลน์-UX-และ-ROI.md](docs/ไปป์ไลน์-UX-และ-ROI.md) |
| **Live** | worker publish วิดีโอก่อน AI, `stream_meta` + client overlay (`bbox_overlay` **บังคับ ON**), sibling pipeline banner |
| **Enterprise schema** | quotas, pipeline ops, stream credentials, event trace, governance tables (024–028) |
| **RBAC** | `ENABLE_RBAC_AUTH=1`, `require_permission` rollout, custom role CRUD, JWT **`assigned_role_code`** + **`permissions[]`**, platform role filter จาก RBAC — [docs/enterprise-schema-migration.md](docs/enterprise-schema-migration.md) Phases 6–10 |
| **Enterprise ops** | export worker, SSO (flag), saved views (API `page_key`: events/pipelines/cameras; UI bar บน pipelines/cameras), worker nodes, **media retention** (snapshots/clips/playground/exports/camera_streams/floor_plans + orphan `camera_previews`), **NOC** (`/app/camera-health`, `/app/ai-studio/drift-alerts`), Settings **Data Exports** + **Delivery Logs** + **Data Integration** (Phases 1–6: mapping/batch/Kafka transport, multipart/S3 media, delivery logs, retry; flag `ENABLE_DATA_INTEGRATION`, RBAC `integrations:*`) |
| **DB** | Alembic head **`044_geo_coordinates`** (001–044; รวม RLS `042`, MFA policy `043`, geo lat/lng `044`) |
| **Hardening (มิ.ย. 69)** | **Redis-backed rate limiter** (per-user key), **OpenTelemetry tracing** (opt-in `OTEL_ENABLED` + Jaeger ใน compose; pin `setuptools<81`), **prod config fail-fast** (`ENVIRONMENT=production`), CI security job (pip-audit/npm audit/gitleaks/trivy + coverage) — ดู memory `enterprise-hardening-2026-06` |
| **Worker realtime** | font cache + lazy draw, **JPEG encode → `asyncio.to_thread`** (`WORKER_THREAD_POOL_SIZE`), **idle-stream gating** (`PUBSUB NUMSUB`), snapshot I/O offload, **InferenceBatcher event-driven** (`INFERENCE_*` env) |
| **Frontend perf/UX** | **lazy-load dialogs**, inline load-error + Retry, live reconnecting indicator, WS backoff jitter; **M3 app shell** + **Command Center Map \| Wall**; welcome wizard i18n (`WELCOME_WIZARD.*` th/en) — [`docs/frontend-ui-chrome.md`](docs/frontend-ui-chrome.md) |
| **Enterprise A–D (มิ.ย. 69)** | **A** i18n CI gate + `MissingTranslationHandler`, audit wiring (17 mutations), Prometheus **alert rules + Alertmanager**, `/livez`+`/readyz` probes, backend coverage gate. **B** Redis **leader-lock** singleton tasks, **Helm chart** (`deploy/helm/ivap`), **Loki+promtail**, PG-HA/backup docs. **C** frontend specs 3→10, worker tests, Playwright E2E, k6. **D** Docker **secrets `_FILE`**, **CSP** tighten + docs gated in prod, **Idempotency-Key** middleware, webhook **HMAC** + **audit immutability** (trigger) + export — ดู memory `enterprise-roadmap-phase-a-2026-06` |
| **Quality E–G (มิ.ย. 69)** | **E** `render-smoke` Playwright vs prod nginx image (blocking CI — กัน CSS regression). **F** frontend **coverage gate** (vitest v8), **ESLint blocking** (ratchet), worker tests. **G** Grafana **API/infra dashboards**, backup **CronJob** (Helm), **OpenAPI** completeness gate + v2 docs, OTel staging profile, **event-envelope JSON Schema + Confluent Schema Registry** (opt-in) |
| **Tenant policy/features (มิ.ย. 69 — kanban W5)** | **4.4 Retention Policy UI** — `PUT /settings/retention` + `RetentionPolicyUpdate` (8 kinds: events/recordings/clips/snapshots/playground/exports/camera_streams/floor_plans) merge เข้า `CompanySetting.retention_policy` ที่ `company_quota_service.get_effective_retention_days` ใช้; แท็บ Settings → **Retention** (`/app/settings/retention`, gated `settings:write`). **4.3 Feature Overrides** — `GET /system/features` เป็น optional-auth, merge `Company.feature_overrides` (whitelist `OVERRIDABLE_FEATURE_KEYS`: client_bbox_overlay/data_integration/integration_s3_media/sso_login, bool-only) ทับ env defaults; superadmin company dialog มี tri-state (Inherit/On/Off); `AuthService` re-fetch features หลัง login + reset ตอน logout. **4.6** pin `torch==2.11.0/torchvision==0.26.0/torchaudio==2.11.0` |
| **Tests** | **~537+** pytest (SQLite) + **~97** frontend Vitest + **render-smoke** (prod image) + Playwright E2E (auth / pipelines / **preset** / live smoke / business-flow); backend `--cov-fail-under=55`, frontend vitest thresholds; **ESLint blocking** (ratchet warnings); `i18n:check` + `helm lint` + OpenAPI-schema gates in CI |
| **Enterprise harden (ส.ค. 69)** | Media S3 Phase 2 API categories via `get_media_storage()`; `company_id` CI heuristic; SystemFeatures ↔ FeatureFlag (`ai_studio`/`sms_gateway`); SMS stub fails closed; promtool+coverage floor 55% in CI |

## 📋 Backlog (ต่ำ / อนาคต)

- Retention **datasets** (ยังไม่ auto-delete — ห้ามลบ asset ที่ยังอ้างอิงใน DB / ใช้เทรนอยู่)
- ~~Retention `camera_previews`~~ ✅ orphan-only sweep ใน `retention_policy.py` (reuse `snapshots_days`; เก็บไฟล์ที่ยังถูก `preview_image_url` อ้างอิง)

---

## อ้างอิงสำหรับ dev

| แหล่ง | ใช้เมื่อ |
|-------|----------|
| `.cursor/rules/project-overview.mdc` | สถาปัตยกรรม + feature flags |
| `.cursor/skills/ivap-full-stack/SKILL.md` | checklist กล้อง / pipelines / live / RBAC |
| `docs/enterprise-schema-migration.md` | migration + RBAC phases |
| `docs/การแก้ปัญหาเบื้องต้น.md` | troubleshooting + pytest/ruff |
