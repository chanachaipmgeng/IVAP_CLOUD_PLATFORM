# Runbook Support — SaaS PPE (ลูกค้าไทย)

**ฉบับร่าง (draft)** · อัปเดต ส.ค. 2569  
**สำหรับ:** ทีม ops / support IVAP (ไม่ใช่ลูกค้าปลายทาง)  
**ครอบคลุม:** pipeline ไม่ start · กล้อง offline · false alarm · escalation

อ้างอิงเชิงลึก: [การแก้ปัญหาเบื้องต้น.md](./การแก้ปัญหาเบื้องต้น.md) · [กล้อง-พรีวิวและ-URL-สตรีม.md](./กล้อง-พรีวิวและ-URL-สตรีม.md) · [สถานะงานที่เหลือ.md](./สถานะงานที่เหลือ.md) · [ops-go-live-checklist.md](./ops-go-live-checklist.md)

---

## 0. ข้อมูลที่เก็บก่อนรับเคส

| ฟิลด์ | ตัวอย่าง |
|-------|----------|
| Tenant / company | Acme Manufacturing |
| `company_id` / admin email | จาก superadmin |
| กล้อง (`camera_id`, ชื่อ) | ทางเข้า A |
| Pipeline (`pipeline_id`, ชื่อ) | PPE Core — Gate A |
| เวลาเริ่มอาการ (TZ) | 16 มิ.ย. 2569 10:41 +07 |
| สิ่งที่ลูกค้าทำล่าสุด | แก้ RTSP URL / Start pipeline |
| Request ID (ถ้ามี) | จาก header `X-Request-ID` ใน API log |

### 0.1 ช่องทาง escalation / prod (กรอกก่อน go-live)

| รายการ | ค่า |
|--------|-----|
| Prod URL / compose project | 【FILL】 เช่น `https://…` / compose project name |
| On-call หลัก (ชื่อ/โทร/LINE) | 【FILL】 |
| On-call สำรอง / escalate ไป engineering | 【FILL】 |
| Grafana / Prometheus URL (ภายใน) | 【FILL】 (dev ตัวอย่าง: Grafana `:3000` / Prometheus `:9090`) |
| ช่องทางแจ้งลูกค้า (อีเมล/LINE กลุ่ม) | 【FILL】 ให้ตรงกับคู่มือลูกค้า |
| SLA ภายในทีม — P1 รับเคส | ≤ **15 นาที** |
| SLA ภายในทีม — P1 แก้ชั่วคราว | ตาม [สัญญา-SaaS-PPE-ข้อจำกัด-AI.md](./สัญญา-SaaS-PPE-ข้อจำกัด-AI.md) §4 (เป้า P1 แก้ชั่วคราว **4 ชม.**) |

**เครื่องมือด่วน (dev/staging):**

```powershell
docker compose logs worker -f --tail=200
docker compose logs api -f --tail=100
docker compose exec api python -m scripts.smoke_go_live --url http://localhost:8000 --ppe-flow
```

---

## 1. Pipeline ไม่ Start / ค้าง Queued / Running แล้วไม่มีภาพ

### 1.1 อาการและสาเหตุที่พบบ่อย

| อาการ UI | สาเหตุที่พบบ่อย | ตรวจอะไรก่อน |
|----------|-----------------|--------------|
| Start แล้วค้าง **Queued** | Worker ไม่รัน / Redis ขาด | `docker compose ps worker redis` |
| **Running** แต่ Live ดำ | Worker เปิดสตรีมไม่ได้ | Worker log: `Failed to open` / reconnect loop |
| **Running** แต่ไม่มี bbox | โมเดลไม่โหลด / cascade ผิด config | Log โหลด model; ตรวจ `ai_config.models[]` |
| Start ถูกปฏิเสธ | กล้อง `is_active=false` หรือ quota | API response / audit |
| หลัง deploy ใหม่ ทุก pipeline หยุด | Worker restart ปกติ | Start ใหม่ทีละตัว |

### 1.2 ขั้นตรวจ (ลำดับ)

1. **Superadmin → Observability** (หรือ Redis): worker heartbeat `ai_vision:worker_heartbeat:*` มี TTL หรือไม่
2. **GET pipeline health** (UI badge batch หรือ API) — degraded / no heartbeat
3. **Worker log** ช่วง Start:
   - โหลด `yolov8n` + `ivap_th_ppe_core_v1.pt` สำเร็จหรือไม่
   - URL สตรีมที่ worker ใช้ (จาก enqueue ตอน Start — **ไม่ใช่** URL ใน DB ถ้ายังไม่ restart)
4. **จาก subnet ของ worker** ทด RTSP/HLS (ไม่ใช่แค่จาก laptop ลูกค้า):
   ```bash
   ffprobe -rtsp_transport tcp "rtsp://user:pass@host:554/path"
   ```
5. **GPU / OOM:** `nvidia-smi` ใน worker — หลาย pipeline พร้อมกันอาจต้องลด `target_fps` / `ai_fps`
6. **Browser camera (`protocol=browser`):** ต้องเปิดหน้า Ingest + **Start sending** — worker อ่านจาก Redis ไม่ใช่ RTSP

### 1.3 แก้ไขมาตรฐาน

| สถานการณ์ | แนวทาง |
|-----------|--------|
| Worker down | `docker compose restart worker` → ลูกค้า Start pipeline ใหม่ |
| โมเดลหาย | ตรวจ mount `./models`, `GET /platform-models/health`, bootstrap script |
| Cascade ว่าง (legacy pipeline) | ตรวจ `ai_config.models[]` มี person + PPE; ส recreate จาก preset `th_ppe_core` |
| แก้ URL กล้องแล้วภาพเก่า | **Stop → Start** pipeline (ระบบ stop อัตโนมัติตอน save กล้องแล้ว) |
| Pipeline 2 ตัวบนกล้องเดียว | Stop ตัวที่ซ้ำ — คง 1 running ต่อกล้อง |

### 1.4 Escalation

- Worker restart 2 ครั้งแล้วยัง queued → ตรวจ Redis queue + สิทธิ์ network ไป Postgres
- OOM ซ้ำ → ลดจำนวน pipeline พร้อมกัน / เปิด `ENABLE_HW_DECODE` / แยก GPU
- บันทึก `pipeline_id`, worker log 50 บรรทัด, ส่ง dev on-call

---

## 2. กล้อง Offline / Ping ไม่ผ่าน / พรีวิวไม่ขึ้น

### 2.1 แยกสถานะ 2 ชั้น (อธิบายลูกค้า)

| สถานะ UI | ความหมาย |
|----------|----------|
| **เปิดใช้งาน** (ฟ้า) | Admin อนุญาตใช้กล้อง — `is_active` |
| **ออนไลน์/ออฟไลน์** (เขียว/แดง) | ผล **Ping** ล่าสุด — connectivity จริง |

Ping ผ่านแต่ Play ไม่ขึ้น → path RTSP อาจผิด (gateway ตอบ port เปิดแต่ stream ไม่มี)

### 2.2 Checklist ตรวจ

1. URL ถูก protocol หรือไม่ (`rtsp` vs `http` + `.m3u8`)
2. **`127.0.0.1` ใน URL** — ใช้ได้เฉพาะ worker อยู่เครื่องเดียวกับ NVR
3. Credential / special char ใน password — encode ใน URL
4. Firewall: worker IP → กล้อง/NVR (พอร์ต RTSP 554, HTTP 8888, ฯลฯ)
5. VPN ลูกค้าหลุด — อาการ intermittent offline
6. **WebRTC URL** (`http://host:8889/...`) — **ไม่ใช้** กับ worker; ใช้ RTSP หรือ HLS

### 2.3 การสื่อสารกับลูกค้า / IT ไซต์

ขอรายการ **F6** จาก checklist:

- IP/port ที่ต้อง whitelist ฝั่ง worker → NVR
- บัญชี RTSP ทดสอบ (read-only)
- ช่วง maintenance กล้อง/NVR

### 2.4 หลังแก้ URL

- API เรียก `stop_running_pipelines_for_camera` — แจ้งลูกค้า toast **pipelines stopped**
- ต้อง **Start pipeline ใหม่** และทด Live 5 นาที

---

## 3. False Alarm / ไม่แจ้ง / แจ้งผิดประเภท

### 3.1 มีกรอบบน Live แต่ไม่มี Event

| สาเหตุ | วิธีตรวจ |
|--------|----------|
| Confidence ต่ำกว่า `event_threshold` | Pipeline dialog / preset 0.35 |
| `event_label_mode=include` ไม่มี label นั้น | Preset v1: เฉพาะ **`head`** — `person`/`helmet` ไม่สร้าง event |
| Detection อยู่นอก **ROI** | ขั้น 3 pipeline — วาด ROI ใหม่ |
| PPE step ไม่รัน | ไม่มี person ในเฟรม → cascade ไม่ crop |
| API event consumer ค้าง | `docker compose logs api` หา `Event consumer` / `XREADGROUP` / `XAUTOCLAIM`; ดู metrics `ai_vision_events_stream_length` + `_pending` |

### 3.2 แจ้งถี่เกิน (False alarm)

| แนวทาง | รายละเอียด |
|--------|-------------|
| **ROI** | จำกัดพื้นที่ทำงาน — ตัดพื้นหลัง/ทางเดิน |
| **event_threshold** | เพิ่มเล็กน้อย (เช่น 0.35 → 0.45) — ทด 24 ชม. |
| **confidence โมเดล PPE** | ใน `ai_config.models[]` step safety_helmet |
| **แสง/มุมกล้อง** | แนะนำลูกค้าปรับตำแหน่ง — บันทึกเป็น B7 KPI ภายใน |
| **หลาย pipeline กล้องเดียว** | Stop ตัวซ้ำ |

**เป้า KPI ภายใน (P1):** หลัง ROI แล้ว &lt; N events/กล้อง/วัน — กำหนดตามไซต์

### 3.3 Event type ไม่ตรง (legacy / ก่อน deploy ล่าสุด)

- Event จาก **`head`** ควรเป็น **`safety_helmet`** ไม่ใช่ `person_detection`
- ถ้ายังเห็น type เก่า: ยืนยัน worker image มี fix `detections_triggering_event()` แล้ว **restart worker**
- Event เก่าใน DB ไม่ retroactive

### 3.4 Overlay แสดง `bottle` ฯลฯ

- Preset ตั้ง `detection_labels: ["person"]` บน step yolov8n แล้ว — pipeline สร้างก่อน fix ต้อง recreate หรือแก้ `ai_config` มือ

---

## 4. แจ้งเตือน LINE / Webhook ไม่มา

1. **Settings → Notifications** — เปิด master switch
2. **Test notification** API/UI สำเร็จหรือไม่
3. Event ถูกสร้างใน DB หรือไม่ (`/app/events`) — แยกปัญหา AI vs ช่องทาง
4. LINE token หมดอายุ / webhook URL 403 / SSL
5. Toastr บนเว็บ — ต้อง login และไม่ใช่หน้า wall; ตรวจ WebSocket `/api/v1/ws/events`

---

## 5. Playbook สั้นตามความรุนแรง

| ระดับ | เงื่อนไข | การตอบ |
|------|----------|--------|
| **P1** | ทุก pipeline ลูกค้าหยุด / ไม่มี event ทั้งไซต์ &gt; 15 นาที | ตรวจ worker + Redis ภายใน 30 นาที |
| **P2** | กล้อง 1 ตัว offline / false alarm สูง | แนะ ROI/threshold + ประสาน IT ไซต์ |
| **P3** | คำถามใช้งาน / ขอ duplicate pipeline | ส่ง [คู่มือลูกค้า-SaaS-PPE.md](./คู่มือลูกค้า-SaaS-PPE.md) |

---

## 6. Post-incident

> เหตุระดับแพลตฟอร์ม (บริการล่มวงกว้าง / ความปลอดภัย) ใช้กระบวนการเต็มใน
> [incident-response.md](./incident-response.md) — SEV levels, บทบาท, comms cadence,
> เทมเพลต postmortem (blameless)

- [ ] บันทึกใน ticket: root cause, เวลาแก้, ผู้ affected
- [ ] ถ้าเป็น config — export snapshot `ai_config` pipeline ก่อน/หลัง
- [ ] ถ้าเป็นโมเดล — พิจารณา rollback `ai_model_versions` (ดู [แนวทางเทรนโมเดล-SaaS-PPE.md](./แนวทางเทรนโมเดล-SaaS-PPE.md))
- [ ] อัปเดต runbook ถ้ามีอาการใหม่

---

## 7. ลิงก์ภายใน

| เอกสาร | ใช้เมื่อ |
|--------|----------|
| [คู่มือลูกค้า-SaaS-PPE.md](./คู่มือลูกค้า-SaaS-PPE.md) | ส่งให้ admin ไซต์ |
| [คู่มือผู้ดูแลระบบ.md](./คู่มือผู้ดูแลระบบ.md) | Flow ครบทุกฟีเจอร์ |
| [ตัวแปรสภาพแวดล้อม-Redis-และ-Worker.md](./ตัวแปรสภาพแวดล้อม-Redis-และ-Worker.md) | Env / Redis keys |
| Smoke sign-off | checklist § G.1 |
| [ops-go-live-checklist.md](./ops-go-live-checklist.md) | วัน go-live: deploy / secrets / soak |
| [สัญญา-SaaS-PPE-ข้อจำกัด-AI.md](./สัญญา-SaaS-PPE-ข้อจำกัด-AI.md) | ขอบเขต AI / SLA ร่าง |

---

*ฉบับร่าง — ก่อน go-live: กรอกช่องทาง escalation, SLA, และ prod URLs ใน §0 และ §5 — คู่กับ [ops-go-live-checklist.md](./ops-go-live-checklist.md)*
