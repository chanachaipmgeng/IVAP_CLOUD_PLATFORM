# IVAP Helm chart

Deploys the IVAP API, AI worker, and frontend to Kubernetes. Docker Compose
remains the dev path; this chart is for clustered/HA deployments and assumes
**managed/external Postgres, Redis, Kafka, and MediaMTX** (point at them via the
secret/config below rather than running them in-cluster).

## Prerequisites
- A Kubernetes cluster + an ingress controller (default `ingressClassName: nginx`).
- Images pushed to your registry (`image.registry`).
- A Secret with the sensitive env the API/worker read.

## Secrets (never commit these)
Create the Secret referenced by `existingSecret` (default `ivap-secrets`):

```sh
kubectl create secret generic ivap-secrets \
  --from-literal=DATABASE_URL='postgresql+asyncpg://USER:PASS@HOST:5432/ivap' \
  --from-literal=REDIS_URL='redis://HOST:6379/0' \
  --from-literal=SECRET_KEY='<32+ char random>' \
  --from-literal=RATELIMIT_STORAGE_URI='redis://HOST:6379/0'
```

Add any other env your deployment needs (Kafka, MediaMTX, SMTP, …) as more keys.

## Install
```sh
helm lint deploy/helm/ivap
helm template ivap deploy/helm/ivap -f my-values.yaml   # render & review
helm upgrade --install ivap deploy/helm/ivap -n ivap --create-namespace -f my-values.yaml
```

### Environment overlays
| File | Purpose |
|------|---------|
| [values.yaml](values.yaml) | Chart defaults (dev-ish / shared base) |
| [values-staging.yaml](values-staging.yaml) | Staging: OTEL on, lighter resources, PDB for API |
| [values-production.yaml](values-production.yaml) | Production: higher replicas/limits, PDB, backup on, RPS HPA optional |

Always layer: `-f values.yaml -f values-<env>.yaml`. Never put passwords in values files.

## What you get
- **api** Deployment + Service + (optional) HPA (CPU; optional RPS via
  prometheus-adapter). Probes hit `/readyz` (DB+Redis) and `/livez`. Safe to
  scale horizontally — singleton maintenance jobs are leader-locked
  (`backend/app/core/leader_lock.py`).
- **worker** Deployment (set `worker.resources.limits."nvidia.com/gpu"` +
  `nodeSelector`/`runtimeClassName` for GPU nodes). Worker autoscaling is
  **not** in-chart — use KEDA / GPU node pools (notes in values-production).
- **frontend** Deployment + Service.
- **PDB** / **NetworkPolicy** stubs (enable per env values).
- **ingress** routing `/api`, `/ws`, `/mediamtx` → API and `/` → frontend, with TLS.

## Key values
See [values.yaml](values.yaml) — replica counts, resources,
`terminationGracePeriodSeconds`, `api.autoscaling`, `podDisruptionBudget`,
`networkPolicy`, and `ingress.host`/`tls`. Ops notes:
[docs/production-runbook-addendum.md](../../../docs/production-runbook-addendum.md).
