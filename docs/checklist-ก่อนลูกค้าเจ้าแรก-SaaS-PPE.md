# Checklist ก่อนลูกค้าเจ้าแรก (SaaS PPE — ประเทศไทย)

รายการงานที่ควร **เก็บ / ทำ / ตรวจ / ทดสอบ** ก่อนเปิด tenant ลูกค้ารายแรกบน IVAP โฟกัส **แพ็กตรวจ PPE** (หมวก + เสื้อสะท้อน) ขายแบบ SaaS

**อัปเดต:** 16 มิ.ย. 2569  
**ที่เกี่ยวข้อง:** [แนวทางเทรนโมเดล-SaaS-PPE.md](./แนวทางเทรนโมเดล-SaaS-PPE.md) · [คู่มือผู้ดูแลระบบ.md](./คู่มือผู้ดูแลระบบ.md) · [การติดตั้งและดีพลอย.md](./การติดตั้งและดีพลอย.md) §8

**สัญลักษณ์**

| สัญลักษณ์ | ความหมาย |
|-----------|----------|
| **P0** | ต้องผ่านก่อน go-live — ลูกค้าใช้ไม่ได้ถ้าขาด |
| **P1** | ควรมี — ลดความเสี่ยง support / ความน่าเชื่อถือ |
| **P2** | หลังลูกค้าแรก 1–4 สัปดาห์ — ขยายแพ็ก/ทีม |
| ✅ | มีในโปรเจ็กต์แล้ว (ต้อง **ตรวจว่า deploy จริงเปิดใช้**) |
| ⬜ | ต้องทำหรือตรวจด้วยมือ |

---

## สรุปเส้นทางลูกค้า (User Journey) ที่ต้องลื่น

```mermaid
flowchart LR
  A[Login] --> B[Locations]
  B --> C[Cameras + Ping]
  C --> D[Pipelines PPE template]
  D --> E[Start pipeline]
  E --> F[Live / Events]
  F --> G[แจ้งเตือน LINE/Email]
  H[Dashboard สรุป] --> F
```

ทุกขั้นใน diagram นี้ = **P0** สำหรับลูกค้า PPE รายแรก

---

## A. โครงสร้างแพลตฟอร์มและ Production (ทีมผู้ให้บริการ)

### A.1 โครงสร้าง Docker / เครือข่าย — P0

| # | งาน | รายละเอียด | สถานะ |
|---|------|------------|--------|
| A1.1 | Deploy full stack | `frontend`, `api`, `worker` (GPU), `postgres`, `pgbouncer`, `redis`, `mediamtx` (ถ้าใช้ WebRTC) | ✅ ⬜ ตรวจ prod |
| A1.2 | เปลี่ยน secrets | `SECRET_KEY`, `POSTGRES_PASSWORD`, `REDIS_PASSWORD`, `GRAFANA_PASSWORD` — ไม่ใช้ค่า seed | ⬜ |
| A1.3 | ปิด debug | `DEBUG=0` ใน API | ⬜ |
| A1.4 | TLS + โดเมน | HTTPS/WSS ผ่าน reverse proxy; `CORS_ORIGINS` ตรงโดเมนลูกค้า | ⬜ |
| A1.5 | Worker ถึงกล้อง | จาก subnet ที่ worker รัน — RTSP/HTTP ไม่ถูก firewall บล็อก (มักต้อง VPN ลูกค้า) | ⬜ |
| A1.6 | Healthchecks ผ่าน | api `/health`, frontend `/`, postgres, redis, pgbouncer | ✅ ⬜ ตรวจ |
| A1.7 | Volumes | `snapshots`, `clips`, `models` (bind `./models`), `camera_previews` | ✅ ⬜ ตรวจ mount |
| A1.8 | Migration head | `alembic upgrade head` → **`045_face_embedding_ivfflat`** | ✅ ⬜ ตรวจ prod DB |
| A1.9 | RBAC backfill | หลัง deploy: `python -m scripts.backfill_rbac` (หรือ entrypoint API) | ✅ ⬜ |

### A.2 GPU / Worker ประสิทธิภาพ — P0

| # | งาน | เป้า / หมายเหตุ | สถานะ |
|---|------|----------------|--------|
| A2.1 | Inference worker รัน + heartbeat | `ai_vision:worker_heartbeat:*` มี TTL; pipeline start ไม่ค้าง queued | ✅ ⬜ |
| A2.2 | โมเดล PPE โหลดได้ | ไฟล์บน `models_store`; health `all_healthy`; worker log โหลดทั้ง yolov8n + ivap_th_ppe_core_v1 | ✅ ⬜ ตรวจ prod |
| A2.3 | `target_fps` / `ai_fps` | ค่าเริ่ม 12/6 — กล้อง 4–8 สายพร้อมกันไม่ OOM | ✅ สคริปต์ `scripts.soak_pipelines` · ⬜ วัดบน GPU จริง |
| A2.4 | `ENABLE_HW_DECODE` | เปิดเมื่อมี NVDEC — ลด CPU หลายสตรีม RTSP | ✅ ⬜ |
| A2.5 | Pipeline heartbeat | `PIPELINE_HEALTH_DEGRADED` เมื่อ worker ค้าง — ทีม ops เห็นใน events | ✅ ⬜ |
| A2.6 | ไม่รัน training-worker บน GPU เดียวกับ inference | ช่วง go-live — แยกเวลาเทรน vs บริการลูกค้า | ⬜ |

### A3. สำรอง มอนิเตอร์ — P1

| # | งาน | รายละเอียด |
|---|------|------------|
| A3.1 | Backup schedule | `scripts/backup.sh` — DB + snapshots/clips/models |
| A3.2 | Restore drill | ทดสอบ `scripts/restore.sh` อย่างน้อย 1 ครั้ง |
| A3.3 | Prometheus/Grafana | scrape `/metrics` (เครือข่ายภายใน); แดชบอร์ด worker/API |
| A3.4 | Log + request-id | ไล่ incident จาก `X-Request-ID` |
| A3.5 | `DATA_RETENTION_DAYS` | กำหนดตามสัญญา SaaS — ไม่เต็มดิสก์ |

### A4. Feature flags สำหรับลูกค้าแรก — P0/P1

| Flag | แนะนำลูกค้าแรก | หมายเหตุ |
|------|-----------------|----------|
| `ENABLE_RBAC_AUTH=1` | เปิด | ใช้ role `company_admin` + `user` |
| `ENABLE_DATA_INTEGRATION` | ปิดหรือเปิดตามสัญญา | ไม่จำเป็นสำหรับ PPE + LINE |
| `ENABLE_KAFKA_BROKER` | ปิด | ลดความซับซ้อน |
| `ENABLE_CLICKHOUSE_ANALYTICS` | ปิด | Analytics 7–30 วันใช้ PG พอ |
| `ENABLE_MEDIAMTX_PUBLISH` | ตาม need | ถ้าขาย WebRTC wall |
| `ENABLE_INTEGRATION_S3_MEDIA` | ปิด | — |

Frontend อ่านผ่าน **`SystemFeaturesService`** — ตรวจ `/system/features` หลัง deploy

---

## B. สินทรัพย์ AI (ก่อนมีลูกค้า)

อ้าง [แนวทางเทรนโมเดล-SaaS-PPE.md](./แนวทางเทรนโมเดล-SaaS-PPE.md) ขั้น 0–1

| # | งาน | P | รายละเอียด |
|---|------|---|------------|
| B1 | Dataset `th-ppe-core-v1` | P0 | template ใน `datasets/th-ppe-core-v1/` — class เป้าหมาย `no_helmet`, `no_vest`, … (รูปจริงยังรอเติม) |
| B2 | เทรน + promote **IVAP TH PPE Core v1** | P0 | ✅ promote แล้ว: job `092bb62c` → `ivap_th_ppe_core_v1.pt`; class จริง **`helmet`, `head`, `vest`** |
| B3 | Global / template AIModel | P0 | `sync_platform_models` + provision tenant |
| B4 | `yolov8n.pt` พร้อมใช้ | P0 | ✅ bootstrap ใน `./models/` |
| B5 | Pipeline preset `th_ppe_core` | P0 | ✅ `POST /pipelines/from-preset` + `ai_config.models[]` |
| B6 | ทดสอบไซต์จริง ≥ 3 สถานการณ์ | P0 | ⬜ manual — เปิด Live/RTSP, ตรวจ events |
| B7 | เกณฑ์ false alarm ภายใน | P1 | กำหนด KPI ทีม (เช่น &lt; N ครั้ง/กล้อง/วัน หลัง ROI) |
| B8 | Playground smoke | P1 | ยืนยันน้ำหนัก PPE บนรูปนิ่งก่อน go-live |
| B9 | แผน rollback | P1 | `ai_model_versions` + rollback ถ้า v1 แย่ |

---

## C. เปิด Tenant ลูกค้าเจ้าแรก (Superadmin)

| # | งาน | P | หน้าจอ / API |
|---|------|---|-------------|
| C1 | สร้าง Company | P0 | `/superadmin/companies` |
| C2 | สร้าง `company_admin` | P0 | `/superadmin/users` หรือ `/app/users?company_id=` |
| C3 | กำหนด quota (ถ้าใช้) | P1 | Enterprise usage / limits |
| C4 | มอบ pipeline template | P0 | Duplicate จากบริษัท Template หรือสร้างมือ |
| C5 | ทดสอบ login ลูกค้า | P0 | `/login` — ภาษาไทย default |
| C6 | เอกสารมอบหมาย | P1 | URL, บัญชี admin, ช่องทาง support |

---

## D. ฟีเจอร์ที่ต้องมีประสิทธิภาพ (ตามเส้นทาง PPE)

### D.1 Authentication & สิทธิ์ — P0

| ฟีเจอร์ | เป้าประสิทธิภาพ | หน้าจอ | สถานะ |
|---------|------------------|--------|--------|
| Login JWT | &lt; 2 s | `/login` | ✅ |
| RBAC โหลด | `/enterprise/rbac/me` ไม่บล็อก sidebar | ทุกหน้า `/app/*` | ✅ ⬜ |
| Logout + WS reset | ไม่ leak events ข้าม user | — | ✅ ⬜ |

**Roles ลูกค้าแรกแนะนำ**

| Role | ใช้ทำ |
|------|--------|
| `company_admin` | ตั้งกล้อง, pipeline, แจ้งเตือน, ดู events |
| `user` | ดู live / events / dashboard อย่างเดียว |

### D.2 กล้อง — P0

| ฟีเจอร์ | เป้าประสิทธิภาพ | หน้าจอ | หมายเหตุ |
|---------|------------------|--------|----------|
| CRUD กล้อง | บันทึก &lt; 3 s | `/app/cameras/list` | ✅ |
| Ping RTSP/HTTP | ตอบภายใน 5–15 s | รายการ + dialog | ✅ ⬜ กับ URL ลูกค้าจริง |
| Preview snapshot | อัปโหลด/จับภาพ grid | กล้อง + pipeline ROI | ✅ |
| `is_active` | ปิดกล้อง → stop pipeline | — | ✅ |
| แก้ `stream_url` | แจ้ง `pipelines_stopped` | Camera dialog | ✅ |
| Chip → Pipelines | นำทางถูก `camera_id` | `/app/cameras/list` | ✅ |

**ไม่บังคับลูกค้าแรก:** browser ingest (`/app/cameras/ingest/:id`) — P2

### D.3 Pipeline — P0 (หัวใจ PPE)

| ฟีเจอร์ | เป้าประสิทธิภาพ | หน้าจอ |
|---------|------------------|--------|
| สร้าง/แก้ pipeline | Dialog 3 ขั้นโหลด algorithms + models &lt; 5 s | `/app/pipelines` |
| Cascade PPE preset | `person_detection` → `safety_helmet` + `run_only_if_person_detected` ใน **`ai_config.models[]`** | ปุ่มสร้างจาก preset หรือ Pipeline dialog |
| ROI rect/polygon | วาดบน snapshot ได้; worker กรอง detection | Pipeline dialog ขั้น 3 |
| `event_label_mode` + `event_labels` | preset ปัจจุบัน: **`include` + `["head"]`** (โมเดล v1); เป้าหมายถัดไป `no_helmet`/`no_vest` หลังเทรนใหม่ | Pipeline dialog Alerts |
| Start pipeline | เข้าคิว → running ภายใน ~30–120 s | รายการ pipeline |
| Stop / bulk stop | ยืนยัน dialog; ไม่ค้างสถานะ | `/app/pipelines` |
| Health batch | badge สถานะ worker | รายการ pipeline |
| Duplicate | copy config สำหรับกล้องที่ 2 | เมนู ⋮ |

**P1:** export CSV/Excel, saved views, grid live thumb (4 สาย)

### D.4 Live & การมองเห็น — P0

| ฟีเจอร์ | เป้าประสิทธิภาพ | หน้าจอ |
|---------|------------------|--------|
| WS stream JPEG | ภาพไม่ค้าง &gt; 5 s; FPS ใกล้ `target_fps` | `/app/live/:pipelineId` |
| Client bbox overlay | กรอบ sync กับ metadata (`bbox_overlay` ON) | Live + `app-bbox-overlay` |
| Sibling pipeline banner | เตือนเมื่อ 2 pipeline กล้องเดียวกัน | Live |
| Live hub overview | ดูภาพรวม pipeline running | `/app/live/overview` |

**P2 ลูกค้าแรก:** Video wall 9 ช่อง (`/app/live/wall`) — ทดสอบถ้าขาย wall

### D.5 Events & แจ้งเตือน — P0

| ฟีเจอร์ | เป้าประสิทธิภาพ | หน้าจอ |
|---------|------------------|--------|
| Event จาก worker → DB | latency &lt; 5 s หลัง detect | `/app/events` |
| Snapshot thumbnail | โหลดเร็วใน list | Events การ์ด/ตาราง |
| Handle / dismiss | อัปเดตสถานะทันที | Event detail |
| Toastr + เสียง (tenant) | ไม่ซ้ำถล้ำ | Layout (ยกเว้น wall/dashboard) |
| LINE / Webhook / Email | ทดสอบส่งจริง | `/app/settings/notifications` |
| เคลียร์ Telegram / Discord / Email recipients | บันทึกแล้ว channel เก่าถูกลบใน DB | `/app/settings/notifications` |
| `POST /settings/test-notification` | ส่งทดสอบสำเร็จ | Settings |

### D.6 Dashboard — P1 (แนะนำมี)

| ฟีเจอร์ | เป้า | หน้าจอ |
|---------|-----|--------|
| KPI + กราฟ 7/30 วัน | โหลด aggregates &lt; 10 s | `/app/dashboard` |
| Alarm wall | คลิกดู snapshot | Dashboard |
| Pending count | badge navbar | Tenant layout |

### D.7 โมเดล & อัลกอริทึม — P1

| ฟีเจอร์ | ใช้เมื่อ | หน้าจอ |
|---------|----------|--------|
| รายการ AI Models | ตรวจ **พร้อมใช้** | `/app/ai-models` (`models:read`) |
| Algorithm store | ขาย story “119 algorithms” | `/app/algorithms` |
| นับโมเดล match ต่อ algorithm | การ์ด algorithms | `/app/algorithms` |

**ไม่จำเป็นลูกค้าแรก:** Training Center, promote (ทีมคุณทำเอง) — P2 สำหรับลูกค้า

### D.8 ฟีเจอร์ที่ **ไม่** ต้องเปิดลูกค้าแรก (ลด scope)

| ฟีเจอร์ | หน้าจอ | เหตุผล |
|---------|--------|--------|
| Face enroll / Face monitor | `/app/users/:id/face`, `/app/face-monitor` | นอกแพ็ก PPE |
| AI Studio training | `/app/ai-studio/training` | ฝั่งผู้ให้บริการ |
| Data Integration | `/app/settings/integration` | Enterprise ภายหลัง |
| SSO | Settings Enterprise | P2 |
| Analytics spatial / ClickHouse | `/app/analytics` | P1 ถ้าขายรายงาน — ไม่ P0 |
| Playback VOD | `/app/live/playback` | P2 ถ้าไม่มี recording |
| E-Map | `/app/locations/:id/map` | P2 |
| Superadmin ops | `/superadmin/*` | เฉพาะทีมคุณ |

---

## E. หน้าจอ — รายการตรวจแยกบทบาท

### E.1 ลูกค้า (`company_admin` / `user`) — ต้องใช้ได้

| P | Route | ตรวจอะไร |
|---|-------|-----------|
| P0 | `/login` | TH/EN, ผิดรหัสแสดงข้อความชัด |
| P0 | `/app/dashboard` | โหลดได้; กราฟไม่ error เปล่า |
| P0 | `/app/locations` | สร้างสถานที่; แก้ `is_active` ใน dialog (edit) |
| P0 | `/app/cameras/list` | เพิ่มกล้อง RTSP, ping, snapshot; สร้างใหม่ส่ง `is_active`, `external_id`, `tags` ครบ |
| P0 | `/app/pipelines` | สร้างจาก template, ROI, start |
| P0 | `/app/live/:id` | มีภาพ + กรอบ |
| P0 | `/app/events` | เห็น event PPE, รูป, เปลี่ยนสถานะ |
| P0 | `/app/settings/notifications` | ตั้ง LINE/token หรือ webhook; ทดสอบเคลียร์ channel |
| P1 | `/app/company` | โปรไฟล์ tenant — ชื่อ, ติดต่อ, โลโก้, locale/timezone |
| P1 | `/app/profile` | แก้ชื่อ-นามสกุล (`full_name`) + เปลี่ยนรหัสผ่าน |
| P1 | `/app/settings/ai` | default confidence บริษัท (ถ้าใช้) |
| P1 | `/app/algorithms` | อ่านอย่างเดียว — อธิบาย PPE ได้ |
| P1 | `/app/ai-models` | เห็นโมเดลพร้อมใช้ (ไม่ต้องอัปโหลด) |
| P1 | `/app/users` | admin เพิ่ม user ดูอย่างเดียว |
| P2 | `/app/live/overview`, `/app/live/wall` | ตามแพ็ก |
| P2 | `/app/analytics` | ถ้าขายรายงาน |

### E.2 ทีมผู้ให้บริการ (Superadmin)

| P | Route | ตรวจอะไร |
|---|-------|-----------|
| P0 | `/superadmin/companies` | สร้าง/แก้ tenant |
| P0 | `/superadmin/models` | global weights PPE |
| P1 | `/superadmin/users` | ค้นหาผู้ใช้ข้ามบริษัท |
| P1 | `/superadmin/observability` | คิว Redis, worker |
| P1 | `/superadmin/audit-logs` | ไล่การกระทำ admin |
| P2 | `/superadmin/feature-flags` | ทดสอบ flag ก่อนเปิด production |

### E.3 UI/UX คุณภาพ (ทุกหน้า P0)

| # | งาน |
|---|------|
| E3.1 | ภาษาไทยครบ key หลัก (`th.json`) — Pipelines, Events, Settings, LIVE_VIEW |
| E3.2 | Mobile: อย่างน้อย **อ่านได้** (admin มักใช้ desktop) |
| E3.3 | Light theme smoke 1 ครั้ง (`data-theme=light`) |
| E3.4 | ไม่มี `window.confirm` — ใช้ ConfirmDialog |
| E3.5 | Skeleton / empty state ไม่ค้าง loading เงียบ |

---

## F. ข้อมูลและเอกสารที่ต้อง “เก็บ” (ไม่ใช่โค้ด)

| # | รายการ | P |
|---|--------|---|
| F1 | สัญญา / ข้อกำหนด SaaS + ข้อจำกัดความแม่นยำ AI | P0 |
| F2 | นโยบาย PDPA — ภาพ snapshot, ระยะเก็บ | P0 |
| F3 | Runbook support — pipeline ไม่ start, กล้อง offline, false alarm | P0 | **draft:** [runbook-support-SaaS-PPE.md](./runbook-support-SaaS-PPE.md) |
| F4 | คู่มือลูกค้า 1–3 หน้า (ไทย): กล้อง → pipeline → แจ้งเตือน | P0 | **draft:** [คู่มือลูกค้า-SaaS-PPE.md](./คู่มือลูกค้า-SaaS-PPE.md) |
| F5 | SLA / เวลาตอบ support | P1 |
| F6 | รายการ port / VPN ที่ลูกค้าเปิดให้ worker | P0 |
| F7 | บัญชีทดสอบ internal แยกจาก production | P1 |

---

## G. ทดสอบรับ (Sign-off) ก่อน Go-Live

### G.1 Smoke วันที่ 1 (P0) — ~2–4 ชม.

**อัตโนมัติ (CLI):**

```powershell
docker compose exec api python -m scripts.smoke_go_live --url http://localhost:8000 --ppe-flow
```

ครอบคลุม: health · platform models · สร้าง pipeline จาก preset `th_ppe_core` · start · ตรวจ `models[]` · stop · restart

**Manual (ยังต้อง sign-off):**

1. [ ] Login `company_admin` → location → กล้อง 1 ตัว → ping ผ่าน (หรือใช้ seed Acme)  
2. [ ] สร้าง pipeline จาก **preset PPE** → ROI (optional) — preset ตั้ง `event_labels` ให้แล้ว  
3. [ ] Start → เปิด `/app/live/:id` — ภาพต่อเนื่อง 5 นาที (**กล้อง browser ต้องเปิด Live** ถึงส่ง frame)  
4. [ ] ตรวจ event label **`head`** ใน `/app/events` (โมเดล v1; เป้าหมายถัดไป `no_helmet`/`no_vest`)  
5. [ ] แจ้งเตือน LINE/Webhook มาถึงจริง  
6. [x] Stop pipeline → สถานะ stopped *(smoke อัตโนมัติ)*  
7. [ ] แก้ `stream_url` → toast pipelines stopped → start ใหม่ได้  

### G.2 ทนทาน 24 ชม. (P1)

1. [ ] Pipeline running ข้ามคืน — ไม่ error ค้าง; heartbeat ปกติ  
2. [ ] Redis/API restart 1 ครั้ง — worker reconnect สตรีม  
3. [ ] ดิสก์ snapshots ไม่เต็มผิดปกติ (retention ทำงาน)  

### G.3 ทดสอบอัตโนมัติ (P1)

```bash
cd backend && pytest -q
cd backend && ruff check app/
cd frontend && npx nx build frontend
docker compose exec api python -m scripts.smoke_go_live --url http://localhost:8000 --ppe-flow
```

เป้า: **~440** tests ผ่าน (หรือตาม CI ปัจจุบัน)

---

## H. ลำดับทำงานแนะนำ (4 สัปดาห์ก่อนลูกค้า)

| สัปดาห์ | โฟกัส |
|---------|--------|
| **W1** | A (prod) + B (dataset เทรน Core) |
| **W2** | B (promote + template) + ทดสอบไซต์จริง + D.3–D.4 |
| **W3** | C (tenant จริง) + F (เอกสาร) + G.1 smoke |
| **W4** | G.2 24h + P1 หน้าจอ/dashboard + go-live |

---

## I. สรุป P0 — ถ้าขาดอย่างใดอย่างหนึ่ง อย่าเปิดลูกค้า

1. Production deploy + secrets + TLS  
2. Worker GPU + โมเดล **IVAP TH PPE Core v1** + **yolov8n** พร้อมใช้  
3. Pipeline template PPE (cascade + event_labels) ทดสอบแล้ว  
4. กล้องลูกค้าเข้าถึงได้จาก worker + ping ผ่าน  
5. Live มีภาพ + Events บันทึก + แจ้งเตือนส่งถึง  
6. บัญชี admin + คู่มือ/runbook ภาษาไทย  

---

*เอกสารนี้เป็นคู่กับ [แนวทางเทรนโมเดล-SaaS-PPE.md](./แนวทางเทรนโมเดล-SaaS-PPE.md) — แผนเทรนโมเดล vs checklist เปิดลูกค้า*
