# Usage metering & soft/hard quotas

Phase 2 tenant lifecycle: daily rollups feed quota checks and an admin dashboard.

## Storage

| Piece | Where |
|---|---|
| Daily counters | `usage_daily_rollups` (`camera_hours`, `inference_count`, `event_count`) |
| Soft/hard limits | `companies.usage_quotas` JSONB `{soft:{…}, hard:{…}}` |
| Metrics keys | `camera_hours_month`, `events_month`, `inference_month` |

## Writers

- **Events / inference:** `event_service.create_event` / `create_events_bulk` → `usage_metering_service.record_events` (also bumps inference 1:1 with events).
- **Camera-hours:** leader-gated sampler (`start_camera_hours_sampler`) every 5 minutes credits `running|starting` pipelines’ distinct cameras × interval hours.

Inject a fake clock in tests via `clock=` on record/check helpers.

## Enforcement

- `company_quota_service.assert_can_start_pipeline` also calls `assert_usage_quota_allows` (hard exceed → 400).
- Soft exceed is advisory only (surfaced on dashboard / metering APIs).

## APIs

| Who | Endpoint |
|---|---|
| Tenant admin | `GET /enterprise/usage`, `GET /enterprise/usage/dashboard` |
| Superadmin | `GET /superadmin/companies/{id}/metering`, `…/quota-dashboard`, `PUT …/usage-quotas` |

`plan_tier` remains the commercial label on `companies`; usage quotas are independent numeric caps.
