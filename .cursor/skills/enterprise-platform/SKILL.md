---
name: enterprise-platform
description: Guides agents working on the IVAP Cloud Platform enterprise stack. Use when adding feature flags, building inference adapters, registering custom_logic algorithms, designing pipeline cascade rules, wiring MLflow / dataset versioning / shadow-model A/B, creating new Alembic migrations, model_type entries, AIModel rollback, RBAC permissions / custom roles / require_permission, or docker-compose ENABLE_* env vars on this repo (IVAP, AI_VISION).
disable-model-invocation: false
---

# IVAP Enterprise Platform Conventions

This project is a multi-tenant CCTV analytics SaaS. Phases 1-4 of the
Enterprise Phased Upgrade Plan established a small set of patterns that
every new feature should follow. Stay inside these patterns unless you have
a concrete reason not to — see [reference.md](reference.md) for the full
phase-by-phase audit and migration map.

## Quick start (do these first)

1. **Multi-tenant**: Every new query MUST filter by `company_id` (or via
   `cameras.company_id` JOIN). Superadmin endpoints accept a
   `?company_id=` query param.
2. **Feature flags live in env + `/system/features`**: Read the flag with
   `_env_truthy("ENABLE_*")` server-side; surface it via the existing
   `system_features` endpoint; the frontend reads it through
   `SystemFeaturesService` and uses the cached signal to pick defaults.
   Never hard-code a transport / backend choice in a component.
3. **Worker plug-ins use registries, not `if/elif` switches**: Inference
   model_types live in `worker/adapters/` (subclass `BaseInferenceAdapter`,
   decorate with `@register_adapter("alias", ...)`). Behavior-on-detections
   logic lives in `worker/custom_logic/` (decorate with
   `@register_custom_logic("code", signature)`). The pipeline_runner
   dispatches through `get_adapter_class()` / `evaluate(code, ...)`.
4. **Frontend dropdowns come from the API, not constants**: model_type
   `mat-select` reads from `ModelTypeService`; algorithm config forms render
   from `algorithm.config_schema` via `JsonSchemaFormComponent`.

## Common tasks

### Add a new feature flag

```python
# backend/app/api/v1/endpoints/system_features.py
class SystemFeaturesResponse(BaseModel):
    my_new_flag: bool = False  # default OFF / safe

def get_system_features() -> SystemFeaturesResponse:
    return SystemFeaturesResponse(
        my_new_flag=_env_truthy("ENABLE_MY_NEW_FLAG", "0"),
        # ...existing fields...
    )
```

```yaml
# docker-compose.yml — add to BOTH api and worker env blocks
api:
  environment:
    ENABLE_MY_NEW_FLAG: ${ENABLE_MY_NEW_FLAG:-0}
worker:
  environment:
    ENABLE_MY_NEW_FLAG: ${ENABLE_MY_NEW_FLAG:-0}
```

```ts
// frontend/src/app/core/services/system-features.service.ts
export interface SystemFeatures {
  my_new_flag: boolean;  // append + extend DEFAULT_FEATURES
}
```

### Add a new inference model_type

1. Create `backend/worker/adapters/<name>_adapter.py`:

```python
from worker.adapters.base import BaseInferenceAdapter, register_adapter

@register_adapter(
    "my_model", "my_model_alias",
    descriptors=(AdapterDescriptor(code="my_model", label="My Model"),),
)
class MyModelAdapter(BaseInferenceAdapter):
    def load(self, weights_path: str, config: dict) -> None: ...
    def predict(self, frame: np.ndarray) -> list[Detection]: ...
```

2. Import it in `backend/worker/adapters/__init__.py` `ensure_adapters_loaded()`.
3. No other change required — `pipeline_runner._load_single_model` calls
   `get_adapter_class()`, `/model-types` endpoint reflects the new entry,
   and the frontend `mat-select` populates on next reload.

### Add a new custom_logic algorithm

```python
# backend/worker/custom_logic/builtin.py (or a new module imported by __init__)
from worker.custom_logic.base import register_custom_logic, CustomLogicSignature

@register_custom_logic(
    "my_rule",
    CustomLogicSignature(inputs=["bboxes"], state="my_rule"),
)
def my_rule(state, frame, detections, config) -> list[dict]:
    """Return a list of trigger payloads when the rule fires."""
```

Then add an `AlgorithmDefinition` row (in `seed_algorithms.py` for
project-wide algorithms) with `code="my_rule"` and a JSON Schema in
`config_schema` so the UI renders the form automatically.

### Write a new Alembic migration

- Filename pattern: `NNN_<snake_case_summary>.py` where `NNN` is the next
  integer after the current head (currently **`036_integration_media_delivery`**). Verify with
  `docker exec ai_vision-postgres-1 psql -U ai_vision_user -d ai_vision_db
  -c "SELECT version_num FROM alembic_version;"`.
- Use `down_revision = "<previous_id>"` not `"<previous_filename>"`.
- For FK loops use `use_alter=True` (see `TrainingSweep.best_job_id`).
- For columns that may already exist on legacy installs, wrap in a guard
  using `op.get_bind().dialect.has_column(...)` — never assume a clean DB.

### Add a "Save to dataset" entry point

Reuse the existing `SaveToDatasetDialogComponent`. Open with
`MatDialog.open(SaveToDatasetDialogComponent, { ...APP_M3_DIALOG_DEFAULTS,
data: { imageUrl, label, suggestedAnnotations } })`. The dialog calls
`AIStudioService.saveImageToDataset` which posts to
`POST /datasets/{id}/save-image`.

### Add or change RBAC permissions / custom roles

1. **Catalog** — append to `DEFAULT_PERMISSIONS` in
   `app/services/rbac_service.py` (custom roles cannot use `*`).
2. **Endpoint guard** — `Depends(require_permission("resource:action"))` in
   `app/api/v1/endpoints/` (prefer over `require_role` for tenant modules).
3. **Custom role CRUD** — `POST/PUT/DELETE /enterprise/rbac/roles` via
   `rbac_service.create_custom_role` / `update_custom_role` / `delete_custom_role`.
4. **User assignment** — `PUT /enterprise/rbac/users/{id}/assignment`; invalidate
   `current_user_cache` on change.
5. **List enrichment** — user rows: `user_service.enrich_user_responses()` adds
   `assigned_role_code` / `assigned_role_name`.
6. **Frontend** — `RbacService.hasPermission()`, `permissionGuard`, Settings →
   Enterprise panel + `RbacRoleDialogComponent`; Users dialog calls
   `EnterpriseService.assignUserRole`. Login JWT includes **`permissions[]`** —
   `TokenService.getPermissions()` for fast UI gating before `/rbac/me` refresh.
7. **Tests** — `test_enterprise_rbac_auth.py` (JWT + saved-view page_key),
   `test_retention_policy.py`, `test_users.py`; flag default in
   `test_enterprise_phases.py` (`rbac_auth`).
8. **Docs** — update `docs/enterprise-schema-migration.md` (Phases 6–10).

### Saved views (governance)

- **`page_key`**: `events` | `pipelines` | `cameras` (required on list; validated on create).
- **Read**: `{page_key}:read` via `_require_saved_view_read` in `enterprise.py`.
- **Shared write**: `{page_key}:write` (not hard-coded `events:write`).
- **Frontend**: `SavedViewsBarComponent` on pipelines + cameras lists; i18n `SAVED_VIEWS.*`.

### Media retention (worker)

- **`worker/retention_policy.py`**: per-tenant `retention_policy` keys —
  `events_days`, `recordings_days`, `snapshots_days`, `clips_days`,
  `playground_days`, `exports_days`, `camera_streams_days`, `floor_plans_days`.
- Orphan sweeps respect DB references (`events`, `cameras.stream_url`,
  `locations.map_image_url`, `data_export_jobs.file_path`).
- Tests: `backend/tests/test_retention_policy.py`.

### Data integration (outbound events)

Phases 1–6 — full blueprint: **`docs/data-integration-blueprint.md`**.

| Layer | Key files |
| --- | --- |
| Schedule | `event_consumer` → `integration_service.schedule_deliveries_for_event` |
| Worker | `app/tasks/integration_worker.py` (single + batch flush) |
| Transports | `integration_transports.py` — `http_webhook`, `kafka_topic` |
| Media | `integration_media.py` — `url`, `http_multipart`, `s3_presigned` |
| Mapping | `integration_mapper.py` — redact, computed fields, batch envelope |
| API | `enterprise.py` — CRUD, preview, test-send, delivery logs, retry |
| UI | `integration-routing-panel.component.ts` |
| Migrations | `031`–`036` on `integration_endpoints` / `integration_deliveries` |

Rules when extending:

1. New transport → register in `integration_transports.py`, not inline in worker.
2. New media mode → extend `integration_media.py` + validate in create/update.
3. Flags: `data_integration` (default ON), `integration_s3_media` (default OFF + bucket),
   `kafka_broker` for `kafka_topic` transport.
4. Tests: `test_integration_media.py`, `test_enterprise_integrations.py`,
   `test_integration_service.py`, flag asserts in `test_enterprise_phases.py`.

## Anti-patterns

- ❌ Hard-coding model_type strings in the frontend (use `ModelTypeService`).
- ❌ `if model_type == 'yolov8': ... elif ...:` in the worker (use adapter
  registry).
- ❌ Hard-coding feature transport choices in components (use
  `SystemFeaturesService`).
- ❌ Adding a `dataset_id` FK without considering `dataset_version_id` —
  any training-job-style table should reference the immutable version.
- ❌ Skipping the `record_version_row` dual-write when updating
  `AIModel.file_path` (Phase 3.7 expects every weight change to land in
  `ai_model_versions` for rollback).
- ❌ Gating admin nav with hard-coded `user.role` when `rbac_auth` is on — use
  `RbacService.hasPermission()`.
- ❌ Editing system RBAC roles via API — reserved codes only; custom roles use
  `is_system=false`.
- ❌ Tracking long-lived state in `pipeline_runner` module globals without
  keying by `pipeline_id` (use `_CUSTOM_LOGIC_STATE`-style dicts).

## SaaS tenant models (go-live)

เมื่อเพิ่ม/แก้ **`create_company`** หรือ seed โมเดลให้ tenant:

- ใช้ **`tenant_provision_service`** (แผน go-live) — ไม่พึ่ง `create_global_ai_model` อย่างเดียว (ไม่มี `company_id` → บริษัทใหม่ไม่ได้แถวอัตโนมัติ)
- ทุก `AIModel` ต้องมี `company_id` + `record_version_row` เมื่อเปลี่ยน `file_path`
- แผน: `docs/แผนปรับปรุงโค้ด-ก่อน-go-live-SaaS-PPE.md` · rule `saas-ppe-go-live.mdc`

## Additional resources

- `reference.md` — phase-by-phase summary, table inventory, and file map.
- `.cursor/rules/enterprise-platform.mdc` — the always-on rule version of
  the most critical conventions.
- **SaaS PPE go-live:** `docs/แผนปรับปรุงโค้ด-ก่อน-go-live-SaaS-PPE.md`, Plan Hub `docs/plan-hub/ivap-plan-kanban.html`
- **Product Hub (นำเสนอ UI):** `docs/product-hub/ivap-product-overview.html`, rule `product-hub.mdc`
