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

## เช็คลิสต์เพิ่ม endpoint ใหม่
- [ ] อยู่ใต้ router ที่มี `tags`.
- [ ] มี `response_model` ถ้าคืน resource ที่มีโครง (หรืออยู่ในกรณียกเว้นด้านบน).
- [ ] ตั้ง `status_code` ให้ตรง (201 สร้าง, 204 ลบ).
- [ ] action ที่อ่อนไหว → เรียก `audit_service.record(...)` (ดู Phase A2).
- [ ] mutating POST ที่ต้องกัน duplicate → รองรับ `Idempotency-Key` (Phase D3).
