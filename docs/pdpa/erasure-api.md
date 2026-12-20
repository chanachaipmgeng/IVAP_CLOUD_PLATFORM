# PDPA erasure & export API (Phase 2)

> Complements [ขั้นตอน-DSR.md](./ขั้นตอน-DSR.md). Counsel review still required before customer-facing SLA claims.

## Data export (portability / access)

Existing enterprise export jobs (`POST /api/v1/enterprise/export-jobs`) now accept:

| `export_type` | Artifact |
|---|---|
| `events` / `users` | JSON |
| `gdpr_full` / `pdpa_full` | ZIP: `manifest.json`, `company.json`, `users.json`, `cameras.json`, `events.json` |

Optional filter for user-scoped packages: `{"subject_user_id": "<uuid>"}` (or `user_id`).

## Erasure request flow

```
pending → approved → executing → completed
                 ↘ rejected
                 ↘ failed (on execute error)
```

| Step | Endpoint | Who |
|---|---|---|
| Request | `POST /api/v1/enterprise/erasure-requests` | tenant admin (`settings:write`) |
| List / get | `GET .../erasure-requests[+/{id}]` | tenant admin |
| Approve / reject | `POST .../erasure-requests/{id}/approve?reject=false` | tenant admin |
| Execute | `POST .../erasure-requests/{id}/execute` | tenant admin |

### User scope (`scope=user`, requires `subject_user_id`)

On execute:

1. Clear `users.face_embedding`
2. Deactivate account + revoke sessions
3. Anonymize `email` / `full_name` (unique `erased-…@erased.invalid`)
4. Append-only audit: `pdpa.erasure_executed` with evidence JSON on the request row

Event media for that person is **not** auto-deleted (hard to attribute reliably). Use retention policy or camera/time filters; company offboarding for full media purge.

### Company scope (`scope=company`)

Reuses `tenant_offboarding_service.purge_tenant_media` (same as `scripts/offboard_tenant_media.py`).

**Media-only by design:** `audit_logs` is append-only and RESTRICTs deleting `companies`. Full DB purge remains a separate legal decision — see [นโยบายเก็บรักษาข้อมูล.md](./นโยบายเก็บรักษาข้อมูล.md).

## Evidence

Every transition writes an audit action (`pdpa.erasure_requested|approved|rejected|executed|failed`). The `erasure_requests.evidence` JSONB stores the execute report for DSR log hand-off.
