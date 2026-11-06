# k6 smoke load tests

Lightweight scenarios against a running API (local compose by default).

## Prerequisites

- [k6](https://k6.io/docs/get-started/installation/) installed locally, **or**
  run via the Docker image in CI / ad-hoc:
  `docker run --rm -i --network host grafana/k6:0.54.0 run - < loadtest/smoke.js`

## Run locally (compose)

```sh
# API on :8000 (seeded tenant admin)
BASE_URL=http://127.0.0.1:8000 \
SMOKE_EMAIL=admin@acmemfg.com \
SMOKE_PASSWORD=password123 \
k6 run loadtest/smoke.js
```

Scenarios in `smoke.js`: **login** → **events list** → **dashboard aggregates**.
Thresholds: `http_req_failed < 5%`, `p95 < 1.5s`, plus per-scenario fail rates.

No production URLs are hardcoded — always pass `BASE_URL`.

## Nightly CI

`.github/workflows/k6-nightly.yml` is a **separate** workflow (`schedule` +
`workflow_dispatch`). It does not gate the main CI Pipeline, so a red k6 run
does not block merges. Point `K6_BASE_URL` / credentials at a reachable staging
or compose host via repo variables when ready.
