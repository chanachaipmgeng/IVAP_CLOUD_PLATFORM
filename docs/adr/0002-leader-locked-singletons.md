# ADR-0002 — งาน singleton เบื้องหลัง gate ด้วย Redis leader-lock

**Status:** Accepted

## Context

มีงานเบื้องหลังที่ต้องรัน **เพียงอินสแตนซ์เดียวทั้งคลัสเตอร์** (exactly-once ต่อรอบ) เช่น
partition maintenance ของตาราง `events`, refresh materialized view (heatmap), retention
cleanup, pipeline health monitor เมื่อ API scale เป็นหลาย replica ถ้าทุก replica รันงานเดียวกัน
จะเกิดงานซ้ำ/แข่งกัน (double DROP partition, ลบซ้ำ) ต้องมีกลไกเลือก "ผู้นำ" หนึ่งตัวที่รันงาน
เหล่านี้ และย้ายไป replica อื่นได้เองเมื่อผู้นำตาย

## Decision

ใช้ **Redis leader-lock** (`app/core/leader_lock.py`): กุญแจเดียวเป็น lease แบบ `SET NX PX`
+ ต่ออายุ/ปล่อยแบบ compare-and-swap (replica แตะ lock ของตัวเองเท่านั้น) มี supervisor
(`run_leader_gated` ใน `main.py`) ที่**สตาร์ทงาน singleton เฉพาะขณะถือ lock** และหยุดเมื่อ
เสียความเป็นผู้นำ — replica อื่นรับช่วงภายในหนึ่ง TTL งานเหล่านี้จึงรันในโปรเซส API เอง ไม่ต้อง
มี worker/broker แยก

## Consequences

- ไม่ต้องเพิ่ม Celery + broker + beat scheduler + worker deployment — ลด moving parts
- งาน singleton รันแม้ deploy แบบไม่มี worker (worker-less) เพราะอยู่ใน API lifespan
- Failover อัตโนมัติภายใน TTL เดียว
- ผูกกับ Redis ให้ healthy (ระบบพึ่ง Redis อยู่แล้ว); ถ้า Redis ล่ม งาน singleton หยุดจนกว่าจะกลับ
- Leader ทำงานหนักกว่าปกติเล็กน้อย — งานพวกนี้เบา (maintenance) จึงยอมรับได้

## Alternatives considered

- **Celery + beat** — เครื่องมือ scheduler ที่โตเต็มวัย แต่ต้องเพิ่ม broker (RabbitMQ/Redis),
  worker pool, และ beat process อีกชั้น — overhead เกินจำเป็นสำหรับงาน maintenance ไม่กี่ตัว
- **Kubernetes CronJob** — ผูกกับ K8s (บาง deploy เป็น docker-compose ล้วน) และแยกตรรกะออก
  จากโค้ดแอป ทำให้ทดสอบ/รันในเครื่อง dev ยากขึ้น
- **ให้ทุก replica รัน + idempotent guard ต่องาน** — เปราะและสิ้นเปลือง (ทุกตัวตื่นมาแข่งกัน)
