# API Versioning & OpenAPI Conventions

แนวทางการกำหนดเวอร์ชัน API, ความครบของ OpenAPI schema, และกลยุทธ์ขึ้น v2.

## เวอร์ชันปัจจุบัน
- ทุก endpoint อยู่ใต้ **`/api/v1`** (URI versioning) — prefix เดียวทั้งระบบ
  (`app/api/v1/api.py`).
- ทุก router ตั้ง `tags=[...]` เพื่อจัดกลุ่มใน Swagger/ReDoc และ client ที่ generate.
  มี **test gate** `backend/tests/test_openapi_schema.py` ยืนยันว่า schema build ได้
  และทุก operation ที่อยู่ใน schema มี tag.
- Swagger `/docs`, ReDoc `/redoc`, และ `/openapi.json` ถูก **ปิดเมื่อ
  `ENVIRONMENT=production`** (ดู `app/main.py`); เปิดใน dev/staging.
- ทุก response แนบ header `api_version` + `server_name` (APIHeadersMiddleware).

## ข้อตกลง response_model
- endpoint ที่คืน **resource ที่มีโครงชัดเจน** ต้องประกาศ `response_model`
  (Pydantic schema) เพื่อให้ OpenAPI/client รู้รูปร่าง และกรอง output.
- กรณีที่ **ตั้งใจไม่มี** `response_model` (ถูกต้องตามดีไซน์):
  - ไฟล์/สตรีม: `Response` / `StreamingResponse` / `FileResponse`
    (export CSV/JSON, artifacts, snapshots).
  - `204 No Content` (ลบ resource).
  - aggregate/ad-hoc dict ที่รูปร่างยืดหยุ่น (เช่น `/dashboard/*` summary/heatmap).
- response_model **ไม่ได้บังคับใน CI** (เป็น convention) — gate บังคับเฉพาะ
  "ทุก operation มี tag + schema build ได้".

## กลยุทธ์ v2 (เมื่อมี breaking change)
ใช้เมื่อจะเปลี่ยนสัญญาแบบ backward-incompatible (ลบ field, เปลี่ยนชนิด, เปลี่ยน
semantics):
1. **เพิ่ม `/api/v2`** เป็น router prefix ใหม่ — คง `/api/v1` ทำงานต่อระหว่าง
   deprecation window (ประกาศล่วงหน้า + ใส่ header `Deprecation` / `Sunset` บน v1).
2. แชร์ service layer เดิม; v2 ต่างเฉพาะ schema/serialization ที่ขอบ (endpoints).
3. ทางเลือกเสริม — **header negotiation**: รับ `Accept-Version: 2` แล้ว route
   ไป handler v2 (ใช้เมื่ออยากคง URL เดิม). URI versioning เป็นค่าเริ่มต้นเพราะ
   cache/log/debug ง่ายกว่า.
4. frontend ตั้ง base ที่ `environment.apiUrl` (`/api/v1`) — เปลี่ยนเป็น v2
   ทีละส่วนได้.

## Deprecation headers (บังคับใช้)
- Route ที่ตั้ง `deprecated=True` ใน FastAPI (เช่น `GET /dashboard/summary`)
  จะได้ header **RFC 8594** `Deprecation: true` และ `Sunset: …` จาก
  `DeprecationHeadersMiddleware` พร้อม alias `X-API-Deprecation` /
  `X-API-Sunset`.
- เมื่อทั้งเวอร์ชัน URI (`v1`) ถูก mark เป็น `DEPRECATED` /
  `SUNSET` ใน `app/utils/api_versioning.py` → header เดียวกันถูกแนบทุก
  response ใต้ `/api/v1/...`.
- อย่าลบ route เก่าโดยไม่มี deprecation window + Sunset date.

## OpenAPI export & client SDK
- Export schema เป็นไฟล์: จาก `backend/` รัน
  `python -m scripts.export_openapi` → เขียน `docs/openapi.json`
  (`--dry-run` ตรวจว่า build ได้โดยไม่เขียนไฟล์). CI job `openapi` รันคำสั่งนี้
  และอัปโหลด artifact.
- SDK generation เป็น stub: `scripts/generate-client-sdk.sh` /
  `scripts/generate_client_sdk.py` (`--dry-run` ได้) ใช้ OpenAPI Generator
  เมื่อมี consumer จริง — อย่า commit ผล `sdk/` จนกว่าจะ publish.

## Idempotency-Key
- Middleware `IdempotencyMiddleware` (Redis, TTL 24h) รองรับทุก
  POST/PUT/PATCH/DELETE ที่ส่ง header `Idempotency-Key`.
- Critical paths ที่ควรส่ง key จาก client: **`POST /api/v1/pipelines`**
  (สร้าง) และ **`PUT /api/v1/events/{id}/handle`** (acknowledge / handle).
- Retry ที่ key เดิมได้ `Idempotency-Replayed: true` และ body เดิม — ไม่สร้าง
  resource ซ้ำ.

## เช็คลิสต์เพิ่ม endpoint ใหม่
- [ ] อยู่ใต้ router ที่มี `tags`.
- [ ] มี `response_model` ถ้าคืน resource ที่มีโครง (หรืออยู่ในกรณียกเว้นด้านบน).
- [ ] ตั้ง `status_code` ให้ตรง (201 สร้าง, 204 ลบ).
- [ ] action ที่อ่อนไหว → เรียก `audit_service.record(...)` (ดู Phase A2).
- [ ] mutating POST/PUT ที่ต้องกัน duplicate → รองรับ `Idempotency-Key`.
- [ ] ถ้า deprecated → ตั้ง `deprecated=True` (middleware จะใส่ headers ให้).
- [ ] หลังเปลี่ยนสัญญาสาธารณะ → รัน `python -m scripts.export_openapi`.
