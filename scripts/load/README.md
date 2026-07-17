# Load tests (k6)

[k6](https://k6.io) scripts for the hot paths. Run **on demand / nightly against
staging** — not per-PR, and never against production without sign-off.

## Install k6
- macOS: `brew install k6` · Windows: `choco install k6` · Linux: see k6 docs · or `docker run grafana/k6`.

## Scripts
| Script | What it stresses | Key thresholds |
| --- | --- | --- |
| [`api-read.js`](api-read.js) | `/dashboard/summary`, `/dashboard/aggregates`, `/events` under 20 VUs | p95 < 500ms, errors < 1% |
| [`ws-soak.js`](ws-soak.js) | 50 idle `/ws/detections` viewers held 30s each | handshake p95 < 1s |

## Run
```sh
# API read paths
k6 run -e BASE_URL=https://staging.example.com -e TOKEN=<jwt> scripts/load/api-read.js

# WebSocket soak
k6 run -e WS_URL=wss://staging.example.com -e PIPELINE_ID=<id> -e TOKEN=<jwt> scripts/load/ws-soak.js
```
`TOKEN` is an access token for a seeded tenant user. A non-zero exit means a
threshold was breached — wire this into a nightly CI job (`grafana/setup-k6-action`)
once a staging target exists.
