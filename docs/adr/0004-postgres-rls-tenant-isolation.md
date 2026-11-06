# ADR-0004 — Postgres RLS เป็น defense-in-depth ของ multi-tenancy

**Status:** Accepted

## Context

IVAP เป็น multi-tenant — ข้อมูลทุกตารางผูกด้วย `company_id` การรั่วข้าม tenant คือความ
เสี่ยงร้ายแรงที่สุดของ SaaS แบบนี้ ชั้นแอปกรอง `company_id` อยู่แล้ว (resolve_tenant + test
suite) แต่ "ชั้นเดียว" หมายถึง **query ที่ลืมกรองแม้ครั้งเดียว = ข้อมูลรั่ว** ต้องมีเกราะที่
บังคับใช้แม้โค้ดพลาด

## Decision

เปิด **Row-Level Security ของ PostgreSQL แบบ FORCE** บนทุกตารางที่มี `company_id`
(migration `042_tenant_rls`) โดย `get_current_user` ตั้ง GUC ระดับ transaction
(`app.current_company_id`) ต่อคำขอ; policy อนุญาตแถวเมื่อ (ก) เป็น platform-level
(`company_id IS NULL`), (ข) ไม่มี tenant context (worker/superadmin/migration เห็นทั้งหมด),
หรือ (ค) `company_id` ตรง context เงื่อนไขสำคัญ: **runtime DB role (`ivap_app`) ต้องไม่ใช่
superuser** ไม่งั้น RLS ถูกข้ามเงียบ ๆ (role นี้สร้างใน `deploy/postgres-init/`)

## Consequences

- query ที่ลืม `WHERE company_id = ...` ยังถูกฐานข้อมูลจำกัดให้ — เกราะชั้นสอง
- ต้องรักษาวินัย: runtime role ไม่เป็น superuser, migration/worker รันเป็น owner (เห็นทั้งหมด
  โดยตั้งใจ), และ **ตารางใหม่ที่มี `company_id` ต้องเพิ่ม policy เดียวกันใน migration ของมัน**
- มี overhead เล็กน้อยต่อ query (ตรวจ policy) — ยอมรับได้เทียบกับความเสี่ยงที่กัน
- FORCE จำเป็นเพราะ app เชื่อมเป็น table owner (owner ปกติ bypass RLS)

## Alternatives considered

- **กรองที่ชั้นแอปอย่างเดียว** — เป็นค่าเริ่มต้นและมี test แล้ว แต่ "ลืมครั้งเดียว = รั่ว"; RLS ทำให้
  ความผิดพลาดของโค้ดไม่กลายเป็น data breach
- **แยก schema/ฐานข้อมูลต่อ tenant** — isolation แข็งแรงมาก แต่ migration/連 ops/สำรอง/ต้นทุน
  พุ่งตามจำนวน tenant และ query ข้าม tenant (superadmin analytics) ทำยาก — เกินจำเป็นที่สเกลนี้
- **แยก physical cluster ต่อ tenant** — สำหรับลูกค้าที่ต้องการ isolation สูงสุดเท่านั้น ไม่ใช่ค่าเริ่มต้น
