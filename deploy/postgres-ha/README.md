# Postgres HA sketches (self-managed)

Companion to [`docs/postgres-ha-และ-backup.md`](../../docs/postgres-ha-และ-backup.md).
These manifests are **sketches** — not applied by the IVAP Helm chart. Prefer a
managed Postgres (RDS/Aurora, Cloud SQL, …) in production when possible.

| Path | Purpose |
|------|---------|
| `cloudnative-pg-cluster.yaml` | CloudNativePG `Cluster` (primary + 1 replica, continuous backup / PITR) |
| `patroni-sketch.yaml` | Patroni + etcd + PgBouncer service sketch (alternative to CNPG) |
| `../helm/ivap/values-ha-data.yaml` | Helm **data-plane** overlay (external DB/Redis/Triton env) — complementary to `values-production.yaml` from `feat/prod-helm-observability` |

## Apply (CloudNativePG)

```bash
# Install operator first: https://cloudnative-pg.io/documentation/
kubectl apply -f deploy/postgres-ha/cloudnative-pg-cluster.yaml
# Point IVAP existingSecret DATABASE_URL at the CNPG RW service, via PgBouncer if used.
```

## PITR restore drill

```bash
./scripts/pitr-restore-drill.sh --dry-run          # checklist only (safe)
./scripts/pitr-restore-drill.sh --provider cnpg    # prints kubectl steps
```

Logical dump drills remain in `./scripts/backup-restore-drill.sh`.

## Related

- Redis HA: [`deploy/redis-sentinel/README.md`](../redis-sentinel/README.md)
- App chart: `deploy/helm/ivap/` (merge `values.yaml` + `values-production.yaml` + `values-ha-data.yaml`)
