# SLO error-budget policy

Companion to [slo.md](./slo.md). Defines how we **spend** and **freeze** on
the API availability / latency budgets already measured by Prometheus
(`ivap-slo-recording` / `ivap-slo-burn-rate` in `prometheus/alert.rules.yml`)
and shown on Grafana **IVAP — SLO** + **IVAP — RED**.

## Budgets (from slo.md)

| SLO | Target | 30-day budget |
|-----|--------|---------------|
| API availability (non-5xx) | 99.9% | **0.1%** ≈ 43 minutes |
| API latency (< 500 ms) | 95% | **5%** of requests may be slower |
| Event e2e p95 | < 5 s | alert-based (no monthly %) |
| Pipeline uptime | best-effort | alert-based |

Burn-rate alerts (fast 14.4× / slow 6× / trickle 3d) page or ticket per
[slo.md § นโยบาย Alert](./slo.md).

## Decision policy

| Error-budget remaining (30d availability) | Change policy |
|-------------------------------------------|---------------|
| **> 50%** left | Ship features normally; keep burn-rate pages on-call |
| **20–50%** left | Prefer reliability work in the same sprint; no risky migrations on Fridays |
| **< 20%** left | Feature freeze for non-critical work; focus on root-cause of burn |
| **Exhausted (0%)** | Freeze until budget recovers or SLO target is formally revised |

Latency budget uses the same spirit: sustained `ApiLatencySloBurn` → treat as
freeze-class until p95 recovers.

## Operating loop

1. **Detect** — burn-rate alert or RED dashboard (`red:api:error_ratio:5m`).
2. **Mitigate** — rollback / scale / flag-off (see [incident-response.md](./incident-response.md)).
3. **Account** — note minutes consumed in the incident ticket (links to Grafana time range).
4. **Recover** — only reopen the freeze when remaining budget is above the band you exited, or after a documented SLO review.

## Related

- Recording rules: `prometheus/alert.rules.yml` groups `ivap-slo-*`, `ivap-red-recording`
- Dashboards: `monitoring/grafana/dashboards/slo.json`, `red.json`
- Synthetic probe: `scripts/synthetic_probe.py` (+ compose profile `synthetic`)
- Load smoke: `loadtest/` (k6)
- Prod ops notes: [production-runbook-addendum.md](./production-runbook-addendum.md)
