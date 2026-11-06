# Chaos drills (compose + stubs)

Safe local drills against Docker Compose. Default mode is **`--dry-run`**
(prints actions only).

| Artifact | Purpose |
|----------|---------|
| `compose-chaos.sh` | Kill worker mid-pipeline, Redis restart, Postgres restart |
| `scenarios.md` | Scenario catalog + expected recovery |
| `litmus/` | LitmusChaos experiment stubs (cluster) |
| `chaos-mesh/` | Chaos Mesh Workflow stubs (cluster) |

```bash
./chaos/compose-chaos.sh --dry-run
./chaos/compose-chaos.sh list
./chaos/compose-chaos.sh worker-kill --dry-run
# After confirming compose project is disposable / staging:
./chaos/compose-chaos.sh redis-restart
```

Requires Docker Compose project from repo root. Does **not** run in CI.
