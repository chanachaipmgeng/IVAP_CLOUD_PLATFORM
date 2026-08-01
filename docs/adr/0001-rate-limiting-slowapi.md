# ADR-0001 — Rate limiting ด้วย slowapi + Redis

**Status:** Accepted

## Context

ต้องจำกัดอัตราคำขอที่ระดับแอปพลิเคชัน โดยเฉพาะ endpoint ที่อ่อนไหว (login, forgot-password,
MFA, SSO, register) เพื่อกัน brute force และ abuse ระบบ deploy เป็นหลาย API replica หลัง
load balancer จึงต้องนับ quota **รวมกันข้าม replica** ไม่ใช่ต่างคนต่างนับ และต้องผูก limit
กับตรรกะราย endpoint (เช่น login 30/นาที/IP) ที่อยู่ในโค้ด

## Decision

ใช้ **slowapi** (`app/core/limiter.py`) เป็น decorator ราย endpoint โดยเก็บ state ใน
**Redis** (`storage_uri = RATELIMIT_STORAGE_URI or REDIS_URL`) — counter จึงแชร์กันทุก replica
และไม่หายเมื่อ restart process มี `RATELIMIT_IN_MEMORY_FALLBACK` ให้ fail-open เมื่อ Redis
ล่ม (จำกัดอัตราไม่ใช่ security control หลัก — brute force ที่แท้จริงคุมด้วย per-account lockout)

## Consequences

- Limit อยู่ติดกับ handler อ่านเข้าใจง่าย, เปลี่ยนต่อ endpoint ได้ทันที
- นับข้าม replica ถูกต้องเพราะ state อยู่ Redis
- เพิ่ม dependency ที่ Redis ต้อง healthy (บรรเทาด้วย fallback)
- Redis เป็น component ที่ระบบมีอยู่แล้ว (cache, pubsub, leader-lock) — ไม่เพิ่มของใหม่

## Alternatives considered

- **nginx `limit_req`** — เร็วและอยู่หน้า app แต่ผูก limit กับ path ใน nginx config แยกจาก
  โค้ด, ปรับตามตรรกะ business ยาก, และนับต่อ nginx instance (ไม่รวมข้าม node ถ้ามีหลาย edge)
- **API gateway (Kong/AWS)** — เกินความจำเป็นสำหรับสเกลปัจจุบัน เพิ่ม infra ที่ต้องดูแล
- **In-memory (ไม่มี Redis)** — พังทันทีเมื่อมีหลาย replica (ต่างคนต่างนับ)
