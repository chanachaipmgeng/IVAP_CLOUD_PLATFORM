# Load tests (k6)

[k6](https://k6.io) scripts for the hot paths. Run **on demand / nightly against
staging** — not per-PR, and never against production without sign-off.

Nightly wiring: [`.github/workflows/load-nightly.yml`](../../.github/workflows/load-nightly.yml)
(cron `15 2 * * *` + `workflow_dispatch`). Full ops checklist:
[`docs/perf-capacity-p2.md`](../../docs/perf-capacity-p2.md).

## Install k6
- macOS: `brew install k6` · Windows: `choco install k6` · Linux: see k6 docs · or `docker run grafana/k6`.

## Scripts
| Script | What it stresses | Key thresholds |
| --- | --- | --- |
| [`api-read.js`](api-read.js) | `/dashboard/summary`, `/dashboard/aggregates`, `/events` under 20 VUs | p95 < 500ms, errors < 1% |
| [`ws-soak.js`](ws-soak.js) | 50 idle `/ws/detections` viewers held 30s each | handshake p95 < 1s |

## Repo secrets (nightly)

| Secret | Required for |
| --- | --- |
| `LOAD_TEST_BASE_URL` | api-read + ws-soak |
| `LOAD_TEST_EMAIL` / `LOAD_TEST_PASSWORD` | login → JWT |
| `LOAD_TEST_PIPELINE_ID` | ws-soak only |

When secrets are empty the workflow **skips green** (prints a hint).

## Run locally
```sh
# API read paths
k6 run -e BASE_URL=https://staging.example.com -e TOKEN=<jwt> scripts/load/api-read.js

# WebSocket soak
k6 run -e WS_URL=wss://staging.example.com -e PIPELINE_ID=<id> -e TOKEN=<jwt> scripts/load/ws-soak.js
```
`TOKEN` is an access token for a seeded tenant user. A non-zero exit means a
threshold was breached.
