# Architecture Decision Records (ADR)

บันทึกการตัดสินใจเชิงสถาปัตยกรรมที่สำคัญของ IVAP — **ทำไม**ถึงเลือกแนวทางหนึ่งเหนืออีก
แนวทาง เพื่อให้คนที่มาทีหลัง (หรือ reviewer/ลูกค้า enterprise) เข้าใจบริบทและไม่รื้อของที่
ตั้งใจทำไว้โดยไม่รู้เหตุผล

รูปแบบ (lightweight): **Context → Decision → Consequences → Alternatives considered**
สถานะ: `Accepted` / `Superseded by ADR-NNNN` / `Deprecated`

| # | หัวข้อ | สถานะ |
|---|--------|-------|
| [0001](0001-rate-limiting-slowapi.md) | Rate limiting ด้วย slowapi + Redis (ไม่ใช่ nginx/API gateway) | Accepted |
| [0002](0002-leader-locked-singletons.md) | งาน singleton เบื้องหลัง gate ด้วย Redis leader-lock (ไม่ใช่ Celery beat) | Accepted |
| [0003](0003-pgvector-not-dedicated-vector-db.md) | pgvector สำหรับ face embedding (ไม่ใช่ vector DB แยก) | Accepted |
| [0004](0004-postgres-rls-tenant-isolation.md) | Postgres RLS เป็น defense-in-depth ของ multi-tenancy | Accepted |
| [0005](0005-media-storage-abstraction.md) | Media storage abstraction (local disk | S3-compatible) | Accepted |

> เพิ่ม ADR ใหม่: คัดลอกโครงจากไฟล์ที่มีอยู่ ตั้งเลขถัดไป และเพิ่มแถวในตารางนี้
