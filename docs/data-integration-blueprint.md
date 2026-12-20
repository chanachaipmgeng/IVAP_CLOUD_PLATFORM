# Blueprint: Data Integration (Event -> Map -> Export to External APIs)

> **สถานะ (ส.ค. 2569):** Phases **1–6 implement แล้ว** ในโค้ด (flag `ENABLE_DATA_INTEGRATION`, UI Settings → Integration / Delivery Logs, migrations 031–036). เอกสารนี้เป็นสเปกอ้างอิง — ไม่ใช่แผนงานค้าง

## 1) Problem & Goal

ต้องการ “ระบบ Data Integration” ที่นำ `event` ของ IVAP (จาก worker/pipeline) ไป:

1. **Normalize เป็น Canonical Event**
2. **กรอง/แมป/ทรานส์ฟอร์ม** ตาม policy ของแต่ละปลายทาง (integration endpoint)
3. **ส่งออกไปยัง API ภายนอก** แบบ reliable (retry, idempotency, dead-letter)
4. **บันทึก audit/telemetry** ว่าส่งสำเร็จ/ล้มเหลวเมื่อไร (พร้อม latency)

เป้าหมายคือทำให้ partner/ระบบอื่นสามารถ consume event ได้อย่างเป็นระบบและปลอดภัย โดยไม่ผูกกับรูปแบบ payload ดิบจาก worker.

## 2) What Exists Today (Foundation)

จากโค้ดปัจจุบัน:

- `backend/app/services/event_consumer.py`
  - รับ payload จาก Redis Stream / pubsub (`ai_vision:events_stream` + live publish)
  - persist เป็น `events` table ผ่าน `create_event()`
  - commit แล้วเรียก `notify_event()` เพื่อส่ง notification (LINE/webhook/email/telegram/discord) และ outbound integration dispatcher
  - มี DLQ ฝั่ง ingestion: `ai_vision:events_dlq`
- `backend/app/services/notification_service.py`
  - ส่ง webhook และช่องทางอื่น + บันทึก `notification_deliveries` ผ่าน `record_delivery()`
- Integration platform (Phases 1–6): `integration_endpoints`, mapping/batch/Kafka transport, `media_delivery_mode`, delivery logs + retry — ดู Settings UI และ checklist ด้านล่าง
- `backend/app/models/event.py`
  - มี `event_type`, `payload` (JSONB), `payload_text`, `snapshot_url`, `clip_url`, `confidence`, `severity`, `dedup_key`, ฯลฯ
- `backend/app/models/notification_delivery.py`
  - audit trail ต่อ channel/success/failed/latency

จุดแข็ง: มี **event pipeline** + **notification delivery audit** + **outbound integration platform** (Phases 1–6) + **DLQ pattern**

## 3) Proposed Architecture (High Level)

### Components

1. **Integration Registry (Per Tenant)**
   - เก็บ endpoint config: URL, auth type, filter, mapping profile, retry policy, contract version
2. **Canonical Event Builder**
   - แปลง `Event` + `payload` เป็น schema กลางสำหรับ mapping (data minimization/sanitization)
3. **Mapping & Transform Engine**
   - กำหนด mapping จาก canonical -> target payload
   - รองรับ conditional fields / computed fields ตาม integration config
4. **Outbound Dispatcher**
   - enqueue job (หรือ outbox row) แล้วส่ง async
   - ใช้ retry/backoff + idempotency key
   - ถ้าล้มเหลวเกิน max attempts -> dead-letter
5. **Delivery Audit**
   - audit สำหรับ integration deliveries โดยเฉพาะ (แยกจาก notification_deliveries)

### Suggested Runtime Placement

- เรียก dispatch หลัง `event_consumer` commit event แล้ว
- Dispatcher ทำงานเป็น background task ใน API หรือเพิ่ม worker/queue ตัวใหม่ (แนะนำแยกในอนาคตเพื่อ scale)

## 4) Data Model (Multi-tenant)

> ทุกตารางต้องมี `company_id` และ query ต้อง filter ตาม `company_id` ตามมาตรฐาน enterprise stack ของโปรเจกต์

### 4.1 `integration_endpoints`
เก็บ config ของปลายทางที่ต้องส่ง event ไปยัง external API

**Key fields (proposal):**

- `id: uuid` (PK)
- `company_id: uuid` (FK)
- `name: string`
- `enabled: bool`
- `endpoint_url: text`
- `http_method: string` (default `POST`)
- `auth_type: string` (`none|bearer|basic|hmac`)
- `auth_config: JSONB` (token/user/password อ้างอิง secret ref หรือเก็บ encrypted blob)
- `headers_template: JSONB` (เช่น static headers เพิ่มเติม)
- `event_filter: JSONB`
  - ตัวอย่าง: `{ "event_types": ["face_recognition"], "severities": ["high"], "pipelines": [...] }`
- `mapping_profile_id: uuid` หรือเก็บ `mapping: JSONB` ต่อ endpoint
- `contract_version: string|int` (ทำ schema evolution)
- `retry_policy: JSONB`
  - `{ "max_attempts": 8, "timeout_sec": 10, "backoff_min": 1, "backoff_max": 60 }`
- `rate_limit: JSONB` (optional)
  - `{ "rps": 5 }`

### 4.2 `integration_deliveries`
audit trail ของ outbound integration (แยกจาก notification_deliveries)

**Key fields (proposal):**

- `id: uuid`
- `company_id: uuid`
- `integration_endpoint_id: uuid`
- `event_id: uuid` (FK -> events)
- `status: string` (`pending|sending|success|failed|dead_letter`)
- `attempt_count: int`
- `latency_ms: float|null`
- `error_detail: text|null`
- `target_request_idempotency_key: string|null`
- `response_status: int|null`
- `response_body_snippet: text|null`
- `payload_preview: JSONB|null` (sanitize แล้ว เพื่อ debugging)
- `created_at`, `updated_at`

### 4.3 Secret storage (แนะนำ)
ไม่ควรเก็บ secret plaintext ใน `auth_config`

เลือกได้ 2 แบบ:

1. **Encrypted JSONB** ใน DB (เหมาะกับสเกลเล็ก/กลาง)
2. Secret manager (ถ้ามี infra เพิ่ม)

Blueprint นี้เสนอแนวทาง 1 แบบ minimal ก่อน

## 5) Canonical Event Contract

> Canonical event เป็น “ข้อกำหนดกลาง” ที่ mapping engine พึ่งพา

ตัวอย่าง canonical schema (ย่อ):

```json
{
  "event": {
    "id": "uuid",
    "type": "face_recognition",
    "severity": "info",
    "status": "pending",
    "confidence": 0.93,
    "occurred_at": "ISO8601",
    "dedup_key": "string"
  },
  "context": {
    "company_id": "uuid",
    "pipeline_id": "uuid",
    "camera_id": "uuid|null",
    "camera_name": "string|null",
    "pipeline_label": "string|null"
  },
  "media": {
    "snapshot_url": "https://...",
    "clip_url": "https://..."
  },
  "detections": [
    {
      "algorithm_code": "smoke_alarm|...",
      "label": "string",
      "matched_user": "Full Name|null",
      "confidence": 0.0,
      "bbox": [x1,y1,x2,y2]
    }
  ],
  "payload": {
    "raw_payload": { "...": "..." }
  }
}
```

### Data minimization / sanitization

- **Strip** sensitive fields ที่ไม่ควรส่ง (เช่น embeddings)
- จำกัดข้อมูลตาม `integration_endpoints.event_filter` + mapping rules
- ตรวจว่า snapshot/clip URL สร้างแบบ public (ใช้ pattern `_build_snapshot_url()` ที่มีอยู่)

## 6) Mapping & Transform Engine

### Mapping Types (ขั้นต่ำที่แนะนำ)

1. **Field mapping** (source path -> target path)
2. **Conditional fields**
   - เช่น `if event.type == "face_recognition" then include matched_user`
3. **Template / expression**
   - ทำให้ computed fields เช่น `severity_score`

### Mapping JSON (ตัวอย่างรูปแบบ)

```json
{
  "contract_version": "1",
  "target": {
    "eventId": "{{event.id}}",
    "type": "{{event.type}}",
    "confidence": "{{event.confidence}}",
    "camera": {
      "id": "{{context.camera_id}}",
      "name": "{{context.camera_name}}"
    },
    "media": {
      "snapshot": "{{media.snapshot_url}}",
      "clip": "{{media.clip_url}}"
    },
    "detections": "{{detections}}"
  },
  "filters": {
    "event_types": ["face_recognition", "yolov8_detection"]
  }
}
```

> Blueprint นี้ไม่บังคับ engine implementation ตอนนี้ แต่ให้ระบุว่าเราต้องมี “preview payload” เพื่อ debug

## 7) Outbound Delivery Semantics

### 7.1 Idempotency

เพิ่ม header ทุก outbound request:

- `X-IVAP-Idempotency-Key: <event_id or dedup_key>`

โดยใช้ strategy:

1. ถ้ามี `event.dedup_key`: ใช้ `dedup_key`
2. else ใช้ `event.id`
3. ผูกกับ `integration_endpoint_id` เพื่อกันชนข้าม endpoint

### 7.2 Retry & Dead-letter

- retry ตาม `integration_endpoints.retry_policy`
- ใช้ exponential backoff + jitter
- ถ้าเกิน `max_attempts`:
  - สถานะเป็น `dead_letter`
  - เก็บ `response_body_snippet` + `error_detail`

### 7.3 Rate Limiting (per endpoint)

- ใช้ token bucket ใน Redis
- บังคับ rps ต่อ integration endpoint

## 8) Security

### 8.1 Auth Types

- `none`
- `bearer` (Authorization: Bearer ...)
- `basic`
- `hmac`

### 8.2 HMAC signing (แนะนำ)

แนวทาง header:

- `X-IVAP-Timestamp: <unix_ms>`
- `X-IVAP-Nonce: <random>`
- `X-IVAP-Signature: HMAC_SHA256(secret, canonical_string)`

canonical string (example):

`<timestamp>\n<nonce>\n<http_method>\n<endpoint_path>\n<body_sha256>`

### 8.3 Allowlist domain

- เก็บ `allowed_hosts` หรือ validate URL host เพื่อกัน SSRF

### 8.4 Data masking

- กำหนด `field_redaction_policy` ต่อ integration endpoint
- ลดความเสี่ยงการส่งข้อมูลใบหน้า/embedding โดยไม่ได้ตั้งใจ

## 9) API Endpoints (Tenant-Scoped)

> ทุก endpoint ใช้ `company_id` จาก auth context หรือ guard/filter ตามมาตรฐาน enterprise

### 9.1 Integration management

- `GET /enterprise/integrations` (list endpoints)
- `GET /enterprise/integrations/templates` (attendance, gate, blacklist, people count, box count)
- `POST /enterprise/integrations` (create)
- `GET /enterprise/integrations/{id}` (get)
- `PATCH /enterprise/integrations/{id}` (update partial)
- `DELETE /enterprise/integrations/{id}` (disable/delete)

### 9.2 Test / Preview

- `POST /enterprise/integrations/{id}/test`
  - สร้าง canonical sample (หรือใช้ `event_id` ที่เลือก)
  - return mapped payload + validate schema
- `POST /enterprise/integrations/{id}/send-sample`
  - ส่งจริง แต่ใช้ test scope (rate-limited)

### 9.3 Delivery audit

- `GET /enterprise/integrations/{id}/deliveries?status=&limit=&cursor=`

## 10) RBAC Permissions (implemented)

Permission strings ใน RBAC catalog (`rbac_service.DEFAULT_PERMISSIONS`):

- `integrations:read` — list/preview (fallback: `settings:read`)
- `integrations:write` — CRUD/test/retry (fallback: `settings:write`)
- `integrations:deliveries:read` — delivery logs (fallback: `integrations:read` / `settings:read`)

Settings UI แสดงแท็บเมื่อ `data_integration` flag ON และผู้ใช้มี `integrations:write` หรือ `settings:write`

## 11) Feature Flag & Rollout Plan

### Flag

- `ENABLE_DATA_INTEGRATION` (default ON via `${ENABLE_DATA_INTEGRATION:-1}`)
- expose ผ่าน `/system/features` เป็น `data_integration`
- ยังปรับได้ผ่าน `.env` ทั้ง local/dev/prod

### Rollout Phases

1. **Phase 1: Webhook modernization (compatible)**
   - ใช้ integration endpoint เป็น “multi-webhook”
   - ส่ง canonical event v1 แต่ mapping จำกัด
2. **Phase 2: Queue + retry + audit**
   - เพิ่ม `integration_deliveries`
   - เพิ่ม retry/backoff + dead-letter
3. **Phase 3: Mapping engine + contract versioning**
   - mapping JSON + preview + schema version
4. **Phase 4: Advanced transforms / batching** (implemented)
   - batch sends via Redis buffer + `batch_enabled` / `batch_max_events` / `batch_flush_seconds`
   - computed fields + redact paths in `mapping_profile`
   - `batch_array_v1` payload mode (single-event array envelope)
   - `contract_version` on outbound batch envelope
5. **Phase 5: Additional transports** (implemented)
   - pluggable transport registry (`integration_transports.py`)
   - `http_webhook` (default) + `kafka_topic` (requires `ENABLE_KAFKA_BROKER=1`)
   - per-endpoint idempotency key `{dedup_key|event_id}:{endpoint_id}`
   - HMAC signing includes `X-IVAP-Nonce`
6. **Phase 6: Media delivery modes** (implemented)
   - `media_delivery_mode`: `url` (default) | `http_multipart` | `s3_presigned`
   - `http_multipart`: snapshot/clip as multipart file fields (`snapshot`, `clip`) + JSON `payload` field (HTTP webhook only, no batch)
   - `s3_presigned`: upload local files to S3/MinIO and replace URLs in outbound JSON (requires `ENABLE_INTEGRATION_S3_MEDIA=1` + `INTEGRATION_S3_BUCKET`)
   - migration `036_integration_media_delivery`

## 12) Implementation Notes (Ties to Existing Code)

จุดที่ต้อง modify/ต่อยอด:

1. `backend/app/services/event_consumer.py`
   - หลัง `create_event + commit`:
     - เรียก `enqueue_integration_jobs(event_id)` (ไม่ส่ง sync ตรงๆ)
2. สร้าง service ใหม่:
   - `backend/app/services/integration_service.py` (fetch endpoints, filter, build canonical)
   - `backend/app/services/integration_dispatcher.py` (send + retry)
   - `backend/app/services/integration_mapper.py` (mapping engine)
3. DB:
   - เพิ่ม migrations สำหรับ `integration_endpoints` และ `integration_deliveries`
4. Security:
   - เพิ่ม `hmac` signer util + secret encryption/decryption
5. Tests:
   - unit test mapping preview
   - integration test dispatch idempotency & retry strategy

## 13) Deliverables Checklist

- [x] DB schema + Alembic migrations (031–036)
- [x] Canonical event builder + sanitization + `PUBLIC_BASE_URL` media links
- [x] Mapping engine (v1) + visual field mapper + preview/test-send API
- [x] Outbound dispatcher (async) + retry/dead-letter + delivery audit
- [x] Settings UI for integration routing (pipeline/event filters, batch, transports, media modes)
- [x] Delivery logs UI + per-row retry + filtered bulk retry
- [x] Feature flag wired into system_features + compose (`ENABLE_DATA_INTEGRATION`, `integration_s3_media`)
- [x] Phase 4: computed fields, redact paths, batch envelope, contract version
- [x] Phase 5: transport registry (`http_webhook`, `kafka_topic`), idempotency per endpoint
- [x] Phase 6: `media_delivery_mode` (`url`, `http_multipart`, `s3_presigned`), `integration_media.py`
- [x] Webhook templates: attendance, gate open, blacklist, people count, box count
- [x] Canonical `facts` สำหรับแมปคน ทะเบียน จำนวนคน และจำนวนกล่อง โดยไม่ต้องอ่าน `payload.detections[]`

## 14) Current implementation notes (Jun 2026)

- Frontend:
  - Settings route: `/app/settings/integration` (`SETTINGS.INTEGRATION_TAB`, `SettingsIntegrationComponent` → `app-integration-routing-panel`)
  - Panel: `frontend/src/app/features/settings/integration-routing-panel.component.ts`
  - Capabilities: destination CRUD, pipeline/event filters, preview/test send, delivery logs, retry UX
- Backend:
  - `GET /enterprise/integrations/{id}` — single endpoint detail
  - Retry endpoints:
    - `POST /enterprise/integrations/deliveries/{delivery_id}/retry`
    - `POST /enterprise/integrations/deliveries/retry-bulk`
  - Service logic includes `pipeline_ids` filter matching and `retry_delivery()` state reset
- UX safeguards:
  - bulk retry button disabled + tooltip when no retryable rows
  - retry summary (`retryable / total`) highlighted when pending retries exist
- Security:
  - `app/utils/integration_url_guard.py` blocks localhost/private/reserved hosts (http/https only)
  - DNS rebinding guard re-validates resolved host IPs at send time (`validate_integration_endpoint_url_at_send`)
  - Redis per-endpoint rate limit (`rate_limit_rps` column + `INTEGRATION_DEFAULT_RPS` env fallback)
- UI advanced fields:
  - visual field mapper for `mapped_v1` (source list + destination field inputs, incl. snapshot/clip URLs)
  - custom headers JSON, preview canonical/outbound payloads
  - `PUBLIC_BASE_URL` resolves relative snapshot/clip paths to absolute URLs in outbound payload
- Phase 4:
  - `integration_mapper.py` — redact_paths, computed_fields, batch envelope
  - batch delivery worker flush (`ai_vision:integration_batch:*` Redis keys)
  - Settings: contract version, batch toggle, computed fields, redact paths, `batch_array_v1` mode
- Phase 5:
  - `integration_transports.py` — HTTP webhook + Kafka topic publishers
  - DB `transport_type` / `transport_config` (migration 035)
  - Settings transport selector + optional Kafka partition key path
- Phase 6:
  - `integration_media.py` — collect local snapshot/clip, multipart attachments, S3 presign
  - DB `media_delivery_mode` (migration 036)
  - Settings media delivery selector; `integration_s3_media` runtime flag
  - Env: `ENABLE_INTEGRATION_S3_MEDIA`, `INTEGRATION_S3_BUCKET`, optional MinIO `INTEGRATION_S3_ENDPOINT`
- Webhook templates (ธ.ค. 2026):
  - `GET /enterprise/integrations/templates` คืน attendance, gate_open, blacklist, people_count, box_count
  - Canonical payload มี `facts`: `person_id`, `person_name`, `known`, `reason`, `plate`, `count_in`, `count_out`, `count_total`, `box_count`, `labels`
  - `event_filter` รับ `identity` (`known` / `unknown`), `person_ids`, `min_box_count` นอกจาก `event_types`, `severities`, `pipeline_ids`
  - Blacklist ส่งเมื่อใบหน้าไม่รู้จัก หรือ `person_id` อยู่ในรายการ ถ้ารายการว่างจะส่งเฉพาะคนที่ไม่รู้จัก
  - เทมเพลตเปิดประตูใส่เลขทะเบียนเมื่อ detection มี `plate` หรือ `text` ถ้ายังไม่มีจะส่งป้ายจากตัวตรวจจับ
  - ไฟล์เทมเพลตอยู่ที่ `backend/app/data/integration_templates/` UI เติม map ให้แล้วผู้ใช้ใส่ URL เอง

