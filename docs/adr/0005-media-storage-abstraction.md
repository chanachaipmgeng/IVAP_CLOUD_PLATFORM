# ADR-0005 — Media storage abstraction (local disk | S3-compatible)

**Status:** Accepted

## Context

Media (snapshot, clip, logo, avatar, floor plan, เสียง, camera preview) ถูกเก็บบน Docker
volume และเสิร์ฟผ่าน FastAPI `StaticFiles` วิธีนี้ผูก API เข้ากับ **ดิสก์ของ node เดียว** —
เมื่อ scale API เป็นหลาย replica ไฟล์ที่ node A เขียนจะไม่มีที่ node B ทำให้ scale แนวนอนไม่ได้
จริง แต่การ cutover ไป object store ทั้งหมดพร้อมกันเสี่ยงและใหญ่

## Decision

แทรก seam กลาง **`MediaStorage`** (`app/services/media_storage.py`, เลือกด้วย
`MEDIA_STORAGE_BACKEND`): `local` = พฤติกรรมดิสก์เดิม, `s3` = S3-compatible (MinIO/AWS)
คืน **presigned GET URL** ค่าเริ่มต้นยังเป็น `local` — ไม่มีอะไรเปลี่ยนจนกว่าจะ opt-in ทำเป็น
**phased**: foundation + migration tooling ก่อน แล้ว rewire จุดเขียน/เสิร์ฟทีละ category

## Consequences

- ปลดล็อก multi-node API ได้เมื่อพร้อม โดยไม่บังคับให้ทุก deploy เปลี่ยนทันที
- แยกจากฟีเจอร์ `INTEGRATION_S3_*` (ส่ง media ออก webhook) ชัดเจน — คนละ concern
- presigned URL หมดอายุ → frontend ต้องดึง URL ใหม่ ไม่แคชข้าม TTL (บันทึกใน runbook)
- ต้องทำ phase 2 (rewire จุดเขียน/serve ทุก category) ให้ครบจึงจะเลิก StaticFiles ได้ —
  ยังไม่เสร็จ ทำ incremental
- media เป็น write-once uuid-suffixed อยู่แล้ว จึง map เข้า object key ตรงไปตรงมา

## Alternatives considered

- **NFS/shared filesystem ระหว่าง node** — แชร์ดิสก์ได้แต่เพิ่ม single point of failure, ตั้ง/ดูแล
  ยาก, ไม่ได้ presigned URL/CDN offload
- **cutover ไป S3 ทีเดียวทั้งหมด** — เสี่ยง (จุดเขียน media เยอะ) และ rollback ยาก; abstraction +
  phased ให้เดินหน้าได้อย่างปลอดภัยและวัดผลได้
- **เก็บ media ใน Postgres (bytea)** — ทำให้ DB บวมและ backup ช้า; ไม่เหมาะกับไฟล์ไบนารีขนาดใหญ่
