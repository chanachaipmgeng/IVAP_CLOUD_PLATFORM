# Changelog

All notable changes to IVAP (Intelligent Video Analytics Platform) are
documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the project intends to adopt [Semantic Versioning](https://semver.org/)
from its first tagged release.

There are no version tags yet (`screen-guide-template-v1.0.0` tags a
documentation template, not the platform). The sections below therefore
group history by date range reconstructed from `git log`; starting with
**Unreleased**, every PR with a user-visible change should add a line here.

## [Unreleased]

### Added
- Five factory pipeline presets that need no new training: restricted area,
  no-vehicle zone, person near vehicle, motionless worker and loading bay.
- Repository standard files: `LICENSE` (proprietary, all rights reserved;
  third-party components keep their own licenses — Ultralytics AGPL-3.0
  noted), `SECURITY.md`, `CONTRIBUTING.md`, this `CHANGELOG.md`,
  `.github/CODEOWNERS`, `.pre-commit-config.yaml`.
- Runtime version pins for local tooling: `backend/.python-version` (3.12),
  `frontend/.nvmrc` (20) and `engines` in `frontend/package.json`.

### Changed
- `GET /algorithms`: `runtime_ready` is now true for a YOLO algorithm only
  when a weight that covers it exists on disk and is available to the
  caller's company. The list is no longer cached for an hour. A custom model
  needs its algorithm code set to make that algorithm selectable.
- Root `.gitignore` now ignores `*.log`, `*.dump`, `*.backup`, `*.sql.gz`,
  `coverage.xml`, `.hypothesis/`, `.ruff_cache/`, `scratch/`,
  `.claude/settings.local.json` and `.claude/worktrees/`.
- README: security row corrected to PyJWT (was "python-jose"); documents
  `backend/docker-compose.yml` as a backend-only dev stack; links the new
  standard files.
- AGENTS.md: removed stale `passlib[bcrypt]` / `bcrypt<4.1` note —
  `app/core/security.py` calls `bcrypt` directly and `requirements.txt`
  pins `bcrypt==4.2.1`.

### Removed
- Stray tracked artifacts: `-w`, `ivap_db.dump`, `scratch/test_nvr_logic.py`,
  `frontend/eslint.config.undefined`, `frontend/e2e/_ph_locations.png`,
  `backend/yolov8n.pt`, 34 training-run images/CSV under
  `models/_train_runs/78bd320e…`, `.claude/settings.local.json`, and the
  stub `backend/docker-compose.dev.yml`.

### Fixed
- Saving the pipeline dialog no longer drops model settings it has no field
  for, such as `detection_labels` and `min_distance_pixels`.
- API shutdown no longer hangs when the event dead-letter consumer is cancelled.

## 2026-08-26 — 2026-11-07 · Enterprise hardening & go-live prep

### Added
- Media storage Phase 2: company logos, avatars, tenant sounds, floor plans
  and camera previews go through `get_media_storage()` (local or S3).
- CI heuristic lint for tenant `company_id` scoping
  (`scripts/check_tenant_company_id.py`).
- Welcome wizard i18n, supervised event consumers, worker queue-depth metric.
- Screen Guide (`docs/screen-guide/`) with light, content-only captures and
  a refresh script.

### Fixed
- Event consumer: skip persist when a peer ingest is in flight and release
  the dedupe key on persist failure (PR #67).
- Platform `SystemFeatures` flags bridged to `FeatureFlagsService`; SMS
  gateway stub is fail-closed until `ENABLE_SMS_GATEWAY`.
- Pipeline presets marked `catalog_ready`; "Plus" preset creation disabled
  until its weights ship.
- Retention: orphan sweep of `camera_previews` honours `snapshots_days`.

### Changed
- Archived the old `IVAP_PROJECT` checkout under `legacy/` and published
  the pending DEV docs (go-live checklist, support runbook, remaining-work
  status).

## 2026-08-01 — 2026-08-10 · Inference backends & Command Center

### Added
- NVIDIA Triton routing for InsightFace (ArcFace embeddings) and the default
  YOLO weight, with local fallback and cooldown; export tooling
  `scripts/export_to_triton.py`.
- Command Center hub (`/app/command-center/map` · `/wall`) with Playback
  deep links.
- Per-pipeline frame-drop and inference-latency alerts/recording rules and
  the `ai-inference` Grafana dashboard.
- S3-compatible media storage backend (foundation) + migration tooling.
- Architecture Decision Records under `docs/adr/`.

### Fixed
- Live / Pipeline / Events hardened against worker restarts.
- CI: render-smoke isolated from auth setup, frontend image built from the
  repo root, pinned Trivy / gitleaks actions.

### Changed
- Theme reworked to the flat "Command HUD" look (graphite + safety amber),
  later evolved into the current Clean SaaS slate + teal tokens.

## 2026-07-17 — 2026-07-27 · Security & platform baseline

### Added
- TOTP MFA with NIST 800-63B password policy; MFA enrollment policy for admin
  roles with server-rendered setup QR; MFA UI and server-side logout
  revocation.
- JWT signing-key rotation via `kid` header.
- PostgreSQL Row-Level Security for tenant isolation (migration `042`).
- Per-tenant data retention job (8 categories, leader-gated, audited) and
  retention settings UI.
- Pipeline auto-resume after worker death; per-pipeline worker metrics.
- Event end-to-end latency metric, SLO definitions, multiwindow burn-rate
  alerts and Grafana SLO dashboard.
- Upload validation by magic bytes with per-category size caps.
- PII/secret redaction in logs; SQL parameter logging disabled.
- Tenant media offboarding script.
- Contract tests (schemathesis) and Alembic up/down tests against a real
  Postgres in CI; CD pipeline with cosign signing and syft SBOM; Dependabot.
- Customer-facing security whitepaper, incident-response runbook, PDPA
  legal-review pack.

### Fixed
- Read-your-writes commit ordering in the DB session middleware;
  `Cache-Control: no-store` on every `/api` response.
- Frontend HTTP cache interceptor invalidates on mutations.
- `<html lang>` follows the active language; single `h1` per page.

### Changed
- ESLint moved to a zero-warning gate; cross-feature import debt cleared by
  moving shared components to `@app/shared`.
- Backend coverage floor ratcheted 50 → 54 → 55 %.

## 2026-04-11 — 2026-07-02 · Initial platform

### Added
- FastAPI async API with multi-tenant companies, users, locations, cameras,
  pipelines, events, API keys, audit log, dashboard analytics, AI Studio
  (playground, datasets, training).
- Asyncio AI worker: RTSP capture, YOLO / InsightFace adapters, cascade
  inference, tracking, snapshots/clips, Redis Streams event bus.
- Angular 21 Nx frontend (zoneless, Signals, Material 3, Tailwind v4,
  th/en i18n) with landing page, tenant and superadmin shells, live view,
  video wall, playback, E-Map, settings.
- Docker Compose stack (PostgreSQL 16 + pgvector, PgBouncer, Redis,
  Prometheus/Grafana/Loki, optional Kafka/ClickHouse/MediaMTX/MinIO),
  Helm chart, CI with lint/test/build/security scans.

[Unreleased]: https://github.com/chanachaipmgeng/IVAP_CLOUD_PLATFORM/compare/main...DEV
