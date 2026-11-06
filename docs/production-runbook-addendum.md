# Production runbook addendum (scale / ops foundations)

Short pointers for Helm prod overlays, HPA, secrets, and restore drills.
Full go-live checklist remains [ops-go-live-checklist.md](./ops-go-live-checklist.md).

## Helm overlays

```sh
# Staging
helm upgrade --install ivap deploy/helm/ivap \
  -f deploy/helm/ivap/values.yaml \
  -f deploy/helm/ivap/values-staging.yaml \
  -n ivap-staging --create-namespace

# Production
helm upgrade --install ivap deploy/helm/ivap \
  -f deploy/helm/ivap/values.yaml \
  -f deploy/helm/ivap/values-production.yaml \
  -n ivap --create-namespace
```

Pin image tags to `sha-<gitsha>` from CD — never promote floating `latest` to prod.
Promotion path: `.github/workflows/cd.yml` (`workflow_dispatch` → `target=production`
with GitHub Environment protection).

## Secrets

- Chart injects **only** via `existingSecret` (default `ivap-secrets`).
- Values files must stay password-free (DATABASE_URL, SECRET_KEY, Redis, etc. live in the Secret / ExternalSecrets).
- Create steps: [deploy/helm/ivap/README.md](../deploy/helm/ivap/README.md) § Secrets.

## HPA

| Component | Mechanism |
|-----------|-----------|
| **API** | HorizontalPodAutoscaler on CPU (`targetCPUUtilizationPercentage`). Optional RPS via prometheus-adapter metric `http_requests_per_second` (`api.autoscaling.targetRequestsPerSecond` in values-production). Requires **metrics-server**; RPS additionally needs prometheus-adapter. |
| **Worker** | Not in-chart. Prefer **KEDA** on Redis queue depth / pipeline count, or GPU node-pool autoscaling. Notes in `values-production.yaml`. |
| **Frontend** | Fixed replicas + PDB; scale manually or add HPA later if needed. |

PDBs: enabled for API (and frontend in prod) so drains do not drop below `minAvailable`.

NetworkPolicy: stub off by default (`networkPolicy.enabled`); turn on only when the CNI enforces policies.

## OTEL

Set `OTEL_ENABLED=1` (ConfigMap / values) and `OTEL_EXPORTER_OTLP_ENDPOINT` to the collector.
App wiring: `backend/app/core/tracing.py` (no-op when disabled). Staging overlay turns OTEL on; production leaves it off until sampling/capacity are validated.

## Restore drill

Follow [postgres-ha-และ-backup.md](./postgres-ha-และ-backup.md):

- Cron / Helm `backup.enabled` + `BACKUP_DATABASE_URL` in the existing Secret
- Non-destructive drill: `./scripts/backup-restore-drill.sh`
- Record results in the drill table in that doc (go-live item `g-a6`)

## Synthetic + load smoke

```sh
# Against local compose (defaults to http://127.0.0.1:8000 — no prod URLs hardcoded)
python scripts/synthetic_probe.py
# or: docker compose --profile synthetic run --rm synthetic-probe

BASE_URL=http://127.0.0.1:8000 k6 run loadtest/smoke.js
```

Nightly k6 is a **separate** workflow (`.github/workflows/k6-nightly.yml`) so default CI stays green.
