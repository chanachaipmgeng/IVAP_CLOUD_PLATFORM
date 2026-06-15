# Enterprise Platform — Phase reference

Phase-by-phase audit of what landed during the Enterprise Phased Upgrade
Plan. Use this as a lookup when you need to find which files / tables a
given capability lives in.

## Phase 1 — Observability & rollout safety

| 1.x | Capability | Key files / tables |
| --- | --- | --- |
| 1.1 | Prometheus metrics on api + worker | `worker/main.py` (METRICS_PORT 9100/9101), API `/metrics` |
| 1.2 | Request-ID + structured logging middleware | `backend/app/middlewares/` |
| 1.3 | Security + API-version headers | `backend/app/middlewares/security_headers.py`, `api_headers.py` |
| 1.4 | Centralised current-user cache | `app/services/current_user_cache.py` |
| 1.5 | Evaluation artifact persistence (results.csv, PR curves, confusion-matrix PNGs) | `model_artifacts` volume, `worker/evaluation_runner.py` |

## Phase 2 — Data shaping for scale

| 2.x | Capability | Key files / tables |
| --- | --- | --- |
| 2.1 | Pgbouncer in front of Postgres | `pgbouncer` service in compose, `DATABASE_URL` → `pgbouncer:5432` |
| 2.2 | GIN `payload jsonb_path_ops` index | migration `008_events_payload_gin.py` |
| 2.3 | Events partitioned by `RANGE (created_at)` monthly | migration `009`, `app/services/events_partition_maintenance.py` |
| 2.4 | `events_heatmap_daily` materialized view + concurrent refresh | migration `010`, `app/services/heatmap_mv_refresh.py` |
| 2.5 | Redis cache for `/dashboard/aggregates` + `/dashboard/spatial-heatmap` | `dashboard_service`, `spatial_analytics_service` |
| 2.6 | Save-to-dataset shortcuts across Playground / Events / Playback | `SaveToDatasetDialogComponent`, `POST /datasets/{id}/save-image` |
| 2.7 | Confirm dialogs replace `window.confirm` | `ConfirmDialogComponent` everywhere |
| 2.8 | Pipeline cascade drag-drop reorder + colour picker for annotation | `pipeline-dialog.component.{ts,html}` |

## Phase 3 — Modular runtime

| 3.x | Capability | Key files / tables |
| --- | --- | --- |
| 3.1 | Inference adapter registry | `worker/adapters/base.py`, `yolo_detection_adapter.py`, `insightface_adapter.py`, `custom_logic_adapter.py` |
| 3.2 | `GET /model-types` from registry | `app/api/v1/endpoints/model_types.py`, `core/services/model-type.service.ts` |
| 3.3 | Custom logic plug-in registry (line crossing, loitering, dwell, crowd) | `worker/custom_logic/{base.py,builtin.py}` |
| 3.4 | Ultralytics tracking (ByteTrack / BoT-SORT) | `worker/models/yolo_detector.py` `enable_tracking`, `yolo_detection_adapter._resolve_tracker_yaml` |
| 3.5 | Algorithm `config_schema` (JSON Schema) + JsonSchemaFormComponent | migration `014`, `algorithm.config_schema`, `seed_algorithms.py` |
| 3.6 | Dataset versioning (immutable snapshots) | migration `015`, `dataset_versions` table, `dataset_service._refresh_root_from_version` |
| 3.7 | AI model versioning v2 (file size, sha256, staged upload, torch.load validate) | migration `016`, `ai_model_versions` table, `app/services/ai_model_versioning.py` |
| 3.8 | Dataset import/export converters (COCO, VOC, CVAT, labelme) | `app/services/dataset_format_converters.py`, `POST /datasets/{id}/import`, `GET /datasets/{id}/export` |

## Phase 4 — MLOps closing the loop

| 4.x | Capability | Key files / tables |
| --- | --- | --- |
| 4.1 | MLflow tracking server (compose profile `mlflow`) | `docker-compose.yml mlflow` service, `worker/yolo_train_runner.py` `_open_mlflow_run` |
| 4.2 | Reproducibility metadata (git sha, torch/ultralytics/cuda, seed) | `collect_runtime_versions()` in `yolo_train_runner.py`, wired in `training_worker.py` |
| 4.3 | Hyperparameter sweeps (`model.tune()` MVP) | migration `017`, `training_sweeps` table, `run_yolo_sweep_sync` |
| 4.4 | Shadow / A-B model evaluation | migration `018`, `pipelines.shadow_model_id`, `shadow_detections`, `app/services/shadow_model_service.py` |
| 4.5 | Promotion gates | migration `019`, `model_promotion_gates` table, `shadow_model_service.evaluate_promotion_gate` |
| 4.6 | Camera health scoring | migration `020`, `camera_health_scores` table, `app/services/camera_health_service.py`, `GET /dashboard/camera-health` |
| 4.7 | Face recognition embedding drift detection | `app/services/face_drift_service.py` |

## Always-on background tasks (lifespan)

- `event_consumer` — Redis pub/sub + (optional) Kafka mirror.
- `events_partition_maintenance` — prepares next month's partition early.
- `heatmap_mv_refresh` — `REFRESH MATERIALIZED VIEW CONCURRENTLY`.

Each one is gated by a feature flag (`ENABLE_*`) defaulted to the safe
state and exposed via `GET /system/features`.

## Worker queue topology

| Redis key / channel | Producer | Consumer |
| --- | --- | --- |
| `ai_vision:task_queue` | API (pipeline start/stop) | `worker/main.py` |
| `ai_vision:playground_queue` | API (`/ai-studio/playground/*`) | `worker/playground_consumer.py` |
| `ai_vision:face_enroll_queue` | API (`/users/{id}/face/enroll`) | `worker/face_enroll_consumer.py` |
| `ai_vision:evaluation_queue` | API (`/ai-studio/evaluate`) | `worker/evaluation_runner.py` |
| `ai_vision:auto_label_queue` | API (`/datasets/{id}/auto-label`) | `worker/auto_label_runner.py` |
| `ai_vision:training_queue` | API (`/ai-studio/train`) | `worker/training_worker.py` |
| `ai_vision:browser_ingest:{feed_id}` (list) | Browser via `WS /ws/browser-ingest/{uuid}` | `pipeline_runner` BRPOP |
| `ai_vision:events` (pub/sub) | `pipeline_runner` | `event_consumer` |
| `ai_vision:pipeline_status` (pub/sub) | `pipeline_runner` | `event_consumer` (status path) |
| `ai_vision:stream:{pid}` (pub/sub) | `pipeline_runner` | Frontend WS `connectStream` |
| `ai_vision:stream_meta:{pid}` (pub/sub) | `pipeline_runner` (AI frames, bbox_overlay) | Frontend WS `connectStream` (JSON metadata) |
| `ai_vision:worker_heartbeat:{worker_id}` | `worker/main.py` heartbeat task | `/worker/stats` reads |
| `ai_vision:pipeline_heartbeat:{pid}` | `pipeline_runner` heartbeat task | `/pipelines/{id}/health` reads |

## Alembic head

Current chain head: **`038_audit_logs_immutable`** (integrations
`031`–`036` after `030_session_policy`; enterprise governance `024`–`029`).
Always bump from the latest head; **`revision` id ≤ 32
chars** (`alembic_version.version_num`). `alembic heads` should report a single id.

## Phase 5 — Enterprise governance (schema 024–029)

| Item | Key files / tables |
| --- | --- |
| Tenant quotas + retention | migration `024`, `company_service.assert_can_*` |
| Pipeline ops + run log | migration `025`, `pipeline_run_log` |
| Camera connectivity + stream credentials | migration `026`, Fernet credentials |
| Event trace + notification deliveries | migration `027` |
| RBAC / SSO / exports / saved views / worker nodes | migration `028`, `/enterprise/*` |
| RBAC data backfill | migration `029`, `scripts/backfill_rbac.py` |
| Permission guards + custom roles (no new migration) | `rbac_service.py`, `require_permission`, Phases 6–10 in `docs/enterprise-schema-migration.md` |
| JWT `permissions[]` + saved-view page_key RBAC | `user_service.authenticate_user`, `enterprise.py` saved-views guards |
| Media retention worker (P1 policy keys) | `worker/retention_policy.py`, `test_retention_policy.py` |
| Settings Data Exports / Delivery Logs UI | `/app/settings/data-exports`, `/app/settings/delivery-logs`; `data-exports-panel`, `notification-logs-panel`, i18n `DATA_EXPORTS` / `NOTIFICATION_LOGS` |
| Settings Data Integration UI | `/app/settings/integration`; `integration-routing-panel`, i18n `INTEGRATION.*`, blueprint `docs/data-integration-blueprint.md` |
| NOC UI | `/app/cameras/health` (`camera-health.component`), `/app/ai-studio/drift-alerts` |

## Data integration migrations (031–036)

| Migration | Purpose |
| --- | --- |
| `031_data_integrations` | `integration_endpoints`, `integration_deliveries` |
| `032_integration_profile_columns` | mapping profile, payload mode |
| `033_integration_rate_limit` | `rate_limit_rps` |
| `034_integration_phase4` | batch settings, contract version |
| `035_integration_transport` | `transport_type`, `transport_config` |
| `036_integration_media_delivery` | `media_delivery_mode` |
| `037_company_profile` | Company logo, legal name, contacts, locale |
| `038_audit_logs_immutable` | Append-only trigger on `audit_logs` |

## Test surface

`backend/tests/test_enterprise_phases.py` covers the safe-default behavior
of every feature flag — keep new flags / migrations covered there.

RBAC-specific: `test_enterprise_rbac_auth.py`, `test_retention_policy.py`,
`test_users.py` (`test_list_users_includes_assigned_role`), enterprise quota/P3–P5
suites in migration doc checklist.
