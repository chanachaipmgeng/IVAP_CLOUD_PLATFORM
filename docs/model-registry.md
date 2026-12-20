# Model registry & worker S3 media

Phase-2 foundation for **model & data governance** (audit §4.5). Extends the
existing ``ai_model_versions`` table — no parallel registry table.

## Model registry

| Concern | Where |
|---|---|
| Weight identity | ``ai_model_versions``: ``file_sha256``, ``storage_uri`` (`file://` \| `s3://`), ``class_list``, ``metrics``, ``dataset_version_id``, ``created_by_user_id`` |
| Parent model | ``ai_models`` (name, type, active ``file_path``) |
| API | ``GET/POST /api/v1/model-registry``, ``GET …/{id}``, ``POST …/{id}/activate`` (RBAC ``models:read`` / ``models:write``) |
| Service | ``app/services/model_registry_service.py`` |
| Bootstrap local weights | ``python -m scripts.register_local_models [--models-dir …] [--dry-run]`` |
| Model card template | [`docs/model-cards/TEMPLATE.md`](./model-cards/TEMPLATE.md) |
| Optional shared registry | ``AI_CORE_REGISTRY_URL`` (or ``AI_CORE_MGMT_URL`` → ``/v1/core/registry``) + ``AI_CORE_API_KEY`` → dual-write to ai-core ``apps/registry`` (:8091); see ``app/services/ai_core_registry.py``. Tenant Postgres stays catalog SoT. See also [`docs/ai-core-cutover.md`](./ai-core-cutover.md). |

### Register a local weight (no S3)

```bash
cd backend
python -m scripts.register_local_models --models-dir ./models --dry-run
python -m scripts.register_local_models --company-slug acme-mfg --activate
# Or point at a backup folder later:
python -m scripts.register_local_models --models-dir "D:/Backup/models" --dry-run
```

Each ``.pt`` is hashed (SHA-256), given a ``file://`` ``storage_uri``, and inserted
as an ``ai_model_versions`` row (find-or-create ``ai_models`` by name).

### Activate

``POST /api/v1/model-registry/{version_id}/activate`` marks that row ``is_current``,
clears siblings, and updates ``AIModel.file_path`` / ``version`` for pipelines.

### Compare versions

``POST /api/v1/ai-models/{model_id}/versions/compare`` asks ai-core to score the
newest non-current version against the active version of the same registry key
``ivap_{company_id}_{name}``. The call needs registry cutover and two labeled
versions. Ultralytics compare also stages the linked dataset version when one
exists. Core off or a single version returns ``available=false`` and leaves the
two-model page at ``/app/ai-studio/compare`` unchanged.

## Worker snapshots / clips → S3

``MEDIA_STORAGE_BACKEND=local`` (default) is unchanged. When set to ``s3``, the
worker persists event snapshots and clips through the same
``get_media_storage()`` seam the API already uses for logos/avatars/etc.

| Layer | Module |
|---|---|
| Encode + ``storage.save`` | ``app/services/worker_media.py`` |
| Pipeline hook | ``worker/media_persist.py`` ← ``pipeline_runner`` |
| Config / MinIO | [`media-storage-s3.md`](./media-storage-s3.md) |

DB still stores the **stable** path ``/snapshots|clips/<uuid>.jpg|mp4``; clients
call ``resolve_media_url`` for a presigned GET when backend is ``s3``.

Unit tests mock boto3 (no live MinIO required) — see ``tests/test_worker_media.py``.

## MLflow (out of scope for this PR)

Compose already ships an optional profile:

```bash
docker compose --profile mlflow up -d mlflow
# UI default: http://localhost:5000
```

Wire training jobs / registry sync to that tracking server in a later PR. This
foundation keeps identity in Postgres so bootstrap and CI stay offline-friendly.

## Out of scope here

SSO, metering, DVC, live MLflow Model Registry UI, frontend screens.
