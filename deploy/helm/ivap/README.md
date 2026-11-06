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

### Data-plane / HA overlay
`values-ha-data.yaml` sets Triton default-path flags and reminds operators that
`DATABASE_URL` / `REDIS_URL` must target HA endpoints (CNPG / Sentinel / managed).
It is complementary to `values-production.yaml` (API HPA/PDB — see
`feat/prod-helm-observability` when merged). Postgres/Redis sketches live under
`deploy/postgres-ha/` and `deploy/redis-sentinel/`.

## What you get
- **api** Deployment + Service + (optional) HPA. Probes hit `/readyz` (DB+Redis)
  and `/livez`. Safe to scale horizontally — singleton maintenance jobs are
  leader-locked in the app (see `backend/app/core/leader_lock.py`).
- **worker** Deployment (set `worker.resources.limits."nvidia.com/gpu"` +
  `nodeSelector`/`runtimeClassName` for GPU nodes).
- **frontend** Deployment + Service.
- **ingress** routing `/api`, `/ws`, `/mediamtx` → API and `/` → frontend, with TLS.

## Key values
See [values.yaml](values.yaml) — replica counts, resources,
`terminationGracePeriodSeconds`, `api.autoscaling`, and `ingress.host`/`tls`.
