# Chaos scenarios

## Compose (local / staging)

| ID | Action | Expect |
|----|--------|--------|
| `worker-kill` | `docker compose kill worker` then `up -d worker` | Pipelines leave `running`/`starting` until worker ack; auto-resume or operator restart; no permanent stuck `stopping` |
| `redis-restart` | `docker compose restart redis` | API rate-limit / event consumer reconnect; XAUTOCLAIM recovers pending; worker control pubsub resumes |
| `postgres-restart` | `docker compose restart postgres` (PgBouncer stays up) | `/readyz` flaps then green; in-flight requests may 500 once; no schema corruption |
| `pgbouncer-restart` | `docker compose restart pgbouncer` | Brief DB blip; pools re-open |

## Cluster stubs

- Litmus: `litmus/worker-pod-kill.yaml` — pod-kill on worker Deployment
- Chaos Mesh: `chaos-mesh/redis-pod-failure.yaml` — pod failure on Redis

Run cluster stubs only in non-prod namespaces with PDB / replicas ≥ 2 where applicable.

## Pass criteria

- API returns `/readyz` within RTO budget after infra restart
- No durable data loss for committed transactions (Postgres)
- Event stream consumer resumes without manual `XGROUP DESTROY`
- Worker does not require host reboot
