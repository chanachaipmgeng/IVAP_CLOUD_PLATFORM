# PostgreSQL: High Availability, Backup & Disaster Recovery

แนวทางทำให้ฐานข้อมูล (จุด single-point-of-failure ที่เหลืออยู่) พร้อมระดับ
enterprise โดยไม่ผูกกับโครงสร้างพื้นฐานแบบใดแบบหนึ่ง เลือกหนึ่งในสองเส้นทาง:

## 1. ตัวเลือกหลัก — Managed Postgres (แนะนำ)
ใช้บริการ managed (AWS RDS/Aurora, Cloud SQL, Azure Database, Neon, …) เพราะได้
HA + failover อัตโนมัติ, PITR, และ backup ที่ทดสอบแล้ว โดยไม่ต้องดูแลเอง:
- เปิด **Multi-AZ / standby replica** เพื่อ failover อัตโนมัติ
- เปิด **automated backups + PITR** (retention ≥ 7 วัน)
- ชี้แอปผ่าน `DATABASE_URL` ไปที่ endpoint ของ managed instance (ผ่าน PgBouncer เดิมได้)
- เอา service `postgres` ออกจาก compose/Helm ใน production (รันเฉพาะ dev)

## 2. ตัวเลือก self-managed — Streaming Replication + PITR
ถ้าต้องรันเอง:
- **Primary + ≥1 hot standby** ผ่าน streaming replication (`wal_level=replica`,
  `max_wal_senders`, replication slot) ใช้ **Patroni + etcd** เพื่อ leader election
  และ failover อัตโนมัติ พร้อม HAProxy/PgBouncer ชี้ไป primary ปัจจุบัน
- **WAL archiving + PITR**: ตั้ง `archive_mode=on`, `archive_command` ส่ง WAL ไป
  object storage; ใช้ **pgBackRest** หรือ **WAL-G** สำหรับ full + incremental +
  restore ตามเวลา (RPO ใกล้ 0, RTO เป็นนาที)
- ทดสอบ **failover และ restore เป็นระยะ** — backup ที่ไม่เคย restore = ไม่มี backup

### Deploy sketches (repo)

| Path | Notes |
|------|-------|
| [`deploy/postgres-ha/cloudnative-pg-cluster.yaml`](../deploy/postgres-ha/cloudnative-pg-cluster.yaml) | CloudNativePG Cluster + ScheduledBackup + PITR recovery comment |
| [`deploy/postgres-ha/patroni-sketch.yaml`](../deploy/postgres-ha/patroni-sketch.yaml) | Patroni/etcd/WAL-G checklist as ConfigMap sketch |
| [`deploy/postgres-ha/README.md`](../deploy/postgres-ha/README.md) | Apply order + drill pointers |
| [`deploy/helm/ivap/values-ha-data.yaml`](../deploy/helm/ivap/values-ha-data.yaml) | Helm data-plane overlay (external DB + Triton flags) — complementary to `values-production.yaml` |
| [`deploy/redis-sentinel/README.md`](../deploy/redis-sentinel/README.md) | Redis Sentinel / managed Multi-AZ notes |

PITR checklist (dry-run safe):

```bash
./scripts/pitr-restore-drill.sh --dry-run
./scripts/pitr-restore-drill.sh --provider cnpg --target-time 2026-11-07T00:00:00Z
```

## Backup ที่มีอยู่ + การตั้งเวลา
สคริปต์ [`scripts/backup.sh`](../scripts/backup.sh) ทำ `pg_dump --format=custom`
ของฐานข้อมูล + archive ของ snapshots/clips/models และ
[`scripts/restore.sh`](../scripts/restore.sh) สำหรับกู้คืน — แต่ต้อง **รันเองหรือ
ตั้งเวลา** (ปัจจุบันไม่มี schedule). เลือกวิธีตามที่ deploy:

> **Go-live W4 (`g-a6` / A#2):** ติ๊กใน [ops-go-live-checklist.md](./ops-go-live-checklist.md) §W4 — ตั้ง cron backup บน prod + restore drill กับข้อมูลจริง + เปิด PITR (managed หรือ WAL archive)

- **Docker Compose / VM** — cron บนโฮสต์:
  ```cron
  # ทุกวัน 02:30 น. เก็บลง /var/backups/ivap แล้วลบที่เกิน 14 วัน
  30 2 * * *  cd /opt/ivap && ./scripts/backup.sh /var/backups/ivap >> /var/log/ivap-backup.log 2>&1
  15 3 * * *  find /var/backups/ivap -maxdepth 1 -type d -mtime +14 -exec rm -rf {} +
  ```
  อย่าลืม **คัดลอก backup ออกนอกเครื่อง** (rsync/`aws s3 sync`) — backup ที่อยู่บน
  โฮสต์เดียวกับ DB ไม่รอด disaster.

- **Kubernetes** — `CronJob` ที่รัน `pg_dump` แล้ว upload ขึ้น object storage
  (หรือใช้ pgBackRest/WAL-G เป็นหลัก แล้วใช้ dump เป็น logical backup เสริม).

## pre-deploy / migration safety
- รัน `alembic upgrade head` เป็น **step แยกก่อน rollout** (เช่น Helm pre-upgrade
  hook / init Job) ไม่ใช่ตอน startup ของหลาย replica พร้อมกัน
- ทำ backup/snapshot ก่อน migration ที่เปลี่ยน schema ใหญ่ และเตรียม path downgrade
- migration ที่หนัก (เช่น index บนตารางใหญ่) ใช้ `CREATE INDEX CONCURRENTLY` เพื่อไม่ล็อก

## เป้าหมาย (ตั้งเป็น SLO)
- **RPO** ≤ 5 นาที (ด้วย WAL archiving/PITR หรือ managed PITR)
- **RTO** ≤ 30 นาที (failover อัตโนมัติ + runbook ที่ซ้อมแล้ว)
- ทดสอบ restore อย่างน้อยไตรมาสละครั้ง และบันทึกผล

## Restore Drill — ซ้อมกู้คืนจริง (บังคับรายไตรมาส)

ใช้ [`scripts/backup-restore-drill.sh`](../scripts/backup-restore-drill.sh) —
**non-destructive**: dump ฐานจริง → restore ลงฐานชั่วคราว `ivap_drill_restore`
บน server เดียวกัน → เทียบจำนวนตาราง + row counts ของตารางหลัก
(companies, users, cameras, pipelines, events, audit_logs) → ลบฐานชั่วคราวทิ้ง

```bash
./scripts/backup-restore-drill.sh            # ค่า default: container ai_vision-postgres-1
./scripts/backup-restore-drill.sh my-pg-ctr  # ระบุ container เอง
```

ถ้า drill ล้มเหลว = backup ใช้ไม่ได้ — ห้ามถือว่ามี backup จนกว่าจะแก้และซ้อมผ่าน

### Drill log

| วันที่ | ผู้รัน | ขนาด dump | เวลา dump | เวลา restore | ตาราง | ผล |
|---|---|---|---|---|---|---|
| 2026-07-17 | Claude (dev env) | 408K | 1s | 3s | 56/56 ✓ (row counts ตรงทุกตาราง) | PASSED |

> หมายเหตุ: ตัวเลขข้างต้นมาจาก dev database ขนาดเล็ก — production ที่มี events
> หลายล้านแถวจะใช้เวลานานกว่ามาก ให้รัน drill กับข้อมูลขนาดจริง (หรือ staging
> ที่ clone จาก production) เพื่อได้ RTO ที่เชื่อถือได้ แล้วบันทึกลงตารางนี้ทุกไตรมาส
