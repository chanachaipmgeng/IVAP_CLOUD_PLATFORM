# ADR-0003 — pgvector สำหรับ face embedding (ไม่ใช่ vector DB แยก)

**Status:** Accepted

## Context

ฟีเจอร์จดจำใบหน้าเก็บ **face embedding เป็นเวกเตอร์ 512 มิติ** ต่อผู้ใช้ และต้องค้นความ
ใกล้เคียง (nearest-neighbour) เพื่อจับคู่ใบหน้า ข้อมูลนี้ผูกกับ `users` (มี `company_id`) และ
ต้องอยู่ใต้กฎ multi-tenancy + PDPA เดียวกับข้อมูลอื่น สเกลปัจจุบันคือหลักพัน–หมื่นเวกเตอร์ต่อ
tenant ไม่ใช่พันล้าน

## Decision

เก็บ embedding เป็นคอลัมน์ **`pgvector` `Vector(512)`** บน PostgreSQL (ตาราง `users`,
migration 001) พร้อม **ivfflat index** (`045_face_embedding_ivfflat`,
`vector_cosine_ops`, `lists=100`) สำหรับ ANN search — ใช้ฐานข้อมูลเดียวกับข้อมูลที่เหลือ
ทั้งหมด

## Consequences

- **Transaction + FK + RLS เดียวกัน**: embedding ถูกลบพร้อม user ด้วย CASCADE, อยู่ใต้ RLS
  ต่อ tenant เหมือนกัน, ลบราย consent ได้ในทรานแซกชันเดียว (สำคัญมากต่อ PDPA/erasure)
- **ไม่มี datastore ที่สองให้ดูแล/sync/backup** — pgvector อยู่ใน pg_dump/restore drill ที่มีอยู่
- Query join กับข้อมูล user/company ได้ตรง ๆ ไม่ต้องประสานสองระบบ
- ข้อจำกัด: ที่สเกลใหญ่มาก (พันล้านเวกเตอร์ / QPS สูงมาก) ivfflat/pgvector อาจสู้ engine เฉพาะ
  ทางไม่ได้ — ยังไม่ใช่โจทย์ปัจจุบัน และย้ายทีหลังได้เพราะ embedding ถูกซ่อนหลัง service layer

## Alternatives considered

- **Vector DB เฉพาะทาง (Milvus / Qdrant / Weaviate / Pinecone)** — เร็ว/สเกลสูงกว่าที่ระดับ
  พันล้านเวกเตอร์ แต่เพิ่ม datastore ที่สองที่ต้อง deploy/backup/secure/sync กับ Postgres,
  ทำ tenant isolation + erasure ให้ตรงกันสองที่ และเสีย consistency ของ transaction เดียว —
  ต้นทุนดูแลไม่คุ้มที่สเกลนี้
- **เก็บเป็น BLOB + brute-force cosine ใน Python** — ไม่มี index, ช้าเมื่อโตขึ้น, ย้ายงานค้นหา
  มาที่ app โดยเปล่าประโยชน์
