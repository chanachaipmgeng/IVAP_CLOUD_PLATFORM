# Redis Sentinel notes (IVAP)

Compose ships a single Redis (`docker-compose.yml` service `redis`). Production
should not rely on that container as the only copy of streams, task queues, and
pub/sub.

## Why Sentinel (or managed Redis)

IVAP uses Redis for:

- Task queue `ai_vision:task_queue`
- Events stream `ai_vision:events_stream` (+ consumer groups / XAUTOCLAIM)
- Live JPEG fanout pub/sub and pipeline status channel
- Rate-limit / token revocation / leader locks

A lone Redis node is an availability and durability risk (RPO for stream backlog).

## Recommended topologies

| Option | When | App `REDIS_URL` |
|--------|------|-----------------|
| **Managed** (ElastiCache, Memorystore, Azure Cache) with Multi-AZ | Prefer | Provider primary endpoint |
| **Redis Sentinel** (3 sentinels + 1 master + ≥1 replica) | Self-managed K8s/VM | See below |
| **Redis Cluster** | Very high key cardinality | Not required for current IVAP key layout |

## Sentinel wiring (sketch)

1. Deploy Redis master + replica(s) and ≥3 Sentinel processes monitoring `mymaster`.
2. Point IVAP at the **master** discovered by Sentinel. `redis-py` / `redis.asyncio`
   accept Sentinel URLs when configured in app code; until native Sentinel URL
   support is wired end-to-end, put a **stable VIP / HAProxy** in front of the
   current master and keep `REDIS_URL=redis://:password@redis-vip:6379/0`.
3. Persist AOF (`appendonly yes`) on the master; size `maxmemory` + eviction
   policy carefully — **do not** use `allkeys-lru` for stream keys used by the
   event consumer.
4. After failover, confirm API `event_consumer` resumes (XAUTOCLAIM) and worker
   control pubsub reconnects (compose chaos: `chaos/compose-chaos.sh redis-restart`).

## Compose / local

Sentinel is **not** enabled in default compose. Use chaos drills against the
single Redis to validate reconnect behavior; promote to Sentinel/managed before
go-live.

## Checklist

- [ ] Multi-AZ or Sentinel quorum documented in the runbook
- [ ] Password / ACL in `existingSecret` (`REDIS_URL`, `RATELIMIT_STORAGE_URI`)
- [ ] Failover drill recorded (API + worker recover without manual flush)
- [ ] Stream maxlen / retention aligned with event durability expectations
