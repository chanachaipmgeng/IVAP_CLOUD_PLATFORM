# Audit หน้าจอทั้งระบบ IVAP

เอกสารนี้รวบรวม **หน้าจอทั้งหมดที่มีในระบบ** — วัตถุประสงค์ ฟังก์ชันหลัก เส้นทางใช้งาน และ checklist สำหรับตรวจว่า **ครอบคลุมโฟลว สวยงาม และใช้งานได้** ก่อนปรับปรุงและเขียนคู่มือลูกค้า

**อัปเดต:** 16 มิ.ย. 2569  
**แหล่งความจริงหน้าจอ (snapshot + hover):** [Product Hub](./product-hub/ivap-product-overview.html) · อาร์เรย์ `SCREENS` ในไฟล์เดียวกัน  
**Route / guard:** [อ้างอิง-หน้า-Frontend-และโครงสร้าง.md](./อ้างอิง-หน้า-Frontend-และโครงสร้าง.md)  
**Go-live PPE:** [checklist-ก่อนลูกค้าเจ้าแรก-SaaS-PPE.md](./checklist-ก่อนลูกค้าเจ้าแรก-SaaS-PPE.md)

---

## วิธีใช้เอกสารนี้

1. **เปิด Product Hub** ในเบราว์เซอร์ (`docs/product-hub/ivap-product-overview.html`) — ดู snapshot + hover (วัตถุประสงค์ / การใช้งาน)
2. **รันแอป** (`nx serve frontend` + API :8000 หรือ Docker) + login ตาม [AGENTS.md](../AGENTS.md)
3. **ไล่ตาม User Journey PPE** (ด้านล่าง) — ทำเครื่องหมาย P0 ใน checklist §7
4. **บันทึกช่อง “หมายเหตุ audit”** ต่อหน้า — ใช้เป็นฐานก่อนเขียน [คู่มือลูกค้า-SaaS-PPE.md](./คู่มือลูกค้า-SaaS-PPE.md)
5. **แคป snapshot:** `.\scripts\capture-product-hub-screenshots.ps1` (ค่าเริ่มต้น: `#main-content` + dark; `-Light` สำหรับธีมสว่าง) → `docs/product-hub/screenshots/{id}.png`

| สัญลักษณ์ | ความหมาย |
|-----------|----------|
| **P0** | ต้องใช้ได้ก่อน go-live ลูกค้า PPE รายแรก |
| **P1** | ควรมี — ลดความเสี่ยง support |
| **P2** | หลังลูกค้าแรก / แพ็กขยาย |
| **Hub** | มี left section rail หรือ settings nav |

---

## สรุปจำนวนหน้าจอ

| กลุ่ม | จำนวนใน Product Hub `SCREENS` | Route เพิ่ม (ยังไม่มี snapshot id) |
|-------|-------------------------------|-------------------------------------|
| Tenant — ปฏิบัติการ (ops) | 8 | — |
| Tenant — ตั้งค่า (config) | 9 | `/app/company`, browser ingest |
| Tenant — AI Studio | 3 | datasets/:id, annotate, training/:id, drift-alerts |
| Tenant — Settings | 4 ใน Hub | security, worker, api-keys, data-exports, delivery-logs, ai |
| Auth / Landing | 5 ใน Hub | — (spec ครบใน [screens/](./screens/README.md)) |
| Superadmin | 6 | logs, docs hub, profile — **spec ครบ** F1–F8 ใน [screens/](./screens/README.md) |
| Error | — | 403, 500, 404 — **spec ครบ** [error-403/404/500](./screens/README.md#platform--error-) |

**รวม tenant หลักใน Hub:** 29 หน้า · **public ใน Hub:** 5 หน้า · **รวมทุก route ที่ลงทะเบียน:** ~55+

---

## User Journey — ลูกค้า SaaS PPE (P0)

```mermaid
flowchart LR
  A[Login] --> B[Locations]
  B --> C[Cameras + Ping]
  C --> D[Pipelines preset th_ppe_core]
  D --> E[ROI optional]
  E --> F[Start pipeline]
  F --> G[Live stream]
  G --> H[Events + snapshot]
  H --> I[แจ้งเตือน LINE/Email]
  J[Dashboard KPI] --> H
```

**ทีมผู้ให้บริการ (ก่อนเปิด tenant):**

```mermaid
flowchart LR
  SA[Superadmin Companies] --> GM[Global Models PPE]
  GM --> T[สร้าง company_admin]
  T --> L[Login tenant]
  L --> B2[Locations → Cameras → Pipelines]
```

---

## โครงสร้าง Navigation (Tenant)

Sidebar แบ่ง 5 กลุ่ม (`tenant-layout.component.ts`):

| กลุ่ม | รายการเมนู | หมายเหตุ |
|-------|------------|----------|
| **Overview** | Dashboard, Analytics | Analytics = P1/P2 สำหรับ PPE starter |
| **Structure** | Locations, Cameras | กล้องมี hub `/app/cameras/list` + `/health` |
| **Live & Events** | Pipelines, Live monitor, Events | Live hub: overview / wall / playback; stream ซ่อน rail → highlight Pipelines |
| **AI** | AI Models, Algorithms, AI Studio, Face Monitor | ซ่อนบางรายการถ้า `plan_tier=ppe_starter` หรือ `ENABLE_AI_STUDIO=false` |
| **Organization** | Company, Users, Settings | Settings มี section rail ย่อย |

**Hubs ที่มี section rail:**

| Hub | Base path | หน้าย่อย |
|-----|-----------|----------|
| Live | `/app/live` | overview, wall, playback, `:pipelineId` (stream) |
| Cameras | `/app/cameras` | list, health, ingest/:feedId (ไม่มี chrome) |
| AI Studio | `/app/ai-studio` | playground, datasets (+ detail/annotate), training (+ detail), drift-alerts |
| Settings | `/app/settings` | notifications, ai, security, retention, worker, enterprise, api-keys, data-exports, delivery-logs, integration |

---

## A. Auth & Landing (นอก `/app`)

รายละเอียดเต็มอยู่ใน [`docs/screens/`](./screens/README.md) — Product Hub เก็บสรุป + snapshot เท่านั้น

| Route | Spec | บทบาท | P | Product Hub id |
|-------|------|--------|---|----------------|
| `/` | [landing.md](./screens/landing.md) | Marketing M3 + brand motion; redirect ถ้า login แล้ว | P2 | `landing` |
| `/login` | [login.md](./screens/login.md) | email/password, TH/EN, SSO (ถ้าเปิด) | **P0** | `login` |
| `/register` | [register.md](./screens/register.md) | Access request — ไม่สร้าง user ทันที | P2 | `register` |
| `/forgot-password` | [forgot-password.md](./screens/forgot-password.md) | Reset ด้วยอีเมล (generic response) | P1 | `forgot-password` |
| `/auth/sso-complete` | [sso-complete.md](./screens/sso-complete.md) | รับ token จาก OIDC callback | P2 | `sso-complete` |

**ตรวจ audit:** ข้อความ error ชัด, ภาษาไทย default, ไม่ leak tenant อื่น — ดู checklist ในแต่ละ spec

---

## B. Tenant — ปฏิบัติการ (Operations)

### B1. แดชบอร์ด — `dashboard` · `/app/dashboard` · **P1**

Spec: [dashboard.md](./screens/dashboard.md)

| หัวข้อ | รายละเอียด |
|--------|-------------|
| **วัตถุประสงค์** | Command Center — KPI, กราฟแนวโน้ม, ป้ายตรวจจับ, เหตุการณ์ล่าสุด, insights |
| **ฟังก์ชัน** | Toolbar M3 (`ivap-filter-toolbar` + `ivap-page-toolbar`); กรอง 7/14/30 วัน + กล้อง/pipeline; stacked bar + labels donut + recent events; WS live banner; insights (hourly, top cameras, heatmap, top pipelines); คลิกการ์ด → `EventDetailDialog` |
| **API** | `GET /dashboard/aggregates` (+ `detections_by_label`, `heatmap_timezone` IANA), `listFaces`, events limit 12 |
| **Usage** | ดูภาพรวม PPE; pending shortcut; ลิงก์ Analytics |

**ตรวจ:** โหลด &lt; 10s; กราฟ/empty-state ไม่ error; toolbar จัดแนวกลาง; pending navbar sync

---

### B2. Analytics — `analytics` · `/app/analytics` · **P2** (PPE starter)

Spec: [analytics.md](./screens/analytics.md)

| หัวข้อ | รายละเอียด |
|--------|-------------|
| **วัตถุประสงค์** | วิเคราะห์เชิงลึก — แนวโน้ม, heatmap, dwell time |
| **ฟังก์ชัน** | กรอง 7/30/90/กำหนดเอง; pipeline/camera; spatial heatmap 20×20; dwell-time; export PDF/Excel/PNG |
| **API** | `GET /dashboard/aggregates`, heatmap timezone IANA |

---

### B3. บันทึกเหตุการณ์ — `events` · `/app/events` · **P0**

| หัวข้อ | รายละเอียด |
|--------|-------------|
| **วัตถุประสงค์** | คลังเหตุการณ์ย้อนหลัง — ตรวจสอบ จัดการสถานะ หลักฐานภาพ |
| **ฟังก์ชัน** | มุมมองการ์ด/ตาราง; กรอง pipeline, สถานะ, กล้อง, ค้นหา, โหมด Face; thumbnail `snapshot_thumbnail_url`; bulk handle/dismiss/delete; live bar + toastr; ลิงก์จาก Playback |
| **Dialog** | `EventDetailDialogComponent` — snapshot, clip, payload, เปลี่ยนสถานะ |
| **PPE** | ตรวจ label **`head`** (โมเดล v1); เป้าหมาย `no_helmet`/`no_vest` หลังเทรนใหม่ |

**ตรวจ:** event จาก worker &lt; 5s; รูปโหลดเร็ว; handle/dismiss ทันที

---

### B4. Live — ศูนย์ดูสด — `live-overview` · `/app/live/overview` · **P0**

Spec: [live-overview.md](./screens/live-overview.md)

| หัวข้อ | รายละเอียด |
|--------|-------------|
| **วัตถุประสงค์** | Hub ดูสด — pipeline running, events ล่าสุด, ทางลัด wall/stream |
| **ฟังก์ชัน** | สรุป pipeline; เหตุการณ์ล่าสุด; ลิงก์ Video Wall / stream เดี่ยว |
| **Layout** | `LiveLayoutComponent` + section rail |

---

### B5. Video Wall — `live-wall` · `/app/live/wall` · **P2**

Spec: [live-wall.md](./screens/live-wall.md)

| หัวข้อ | รายละเอียด |
|--------|-------------|
| **วัตถุประสงค์** | NOC หลายช่อง — layout 1×1 / 2×2 / 3×3 |
| **ฟังก์ชัน** | กำหนด pipeline ต่อช่อง; WS JPEG ต่อช่อง; toast/เสียงในเพจ (ไม่ซ้ำ layout หลัก) |

---

### B6. Playback — `playback` · `/app/live/playback` · **P2**

Spec: [playback.md](./screens/playback.md)

| หัวข้อ | รายละเอียด |
|--------|-------------|
| **วัตถุประสงค์** | วิดีโอบันทึก Enterprise + เชื่อม events |
| **ฟังก์ชัน** | เลือกกล้อง/ช่วงเวลา; รายการ `video_recordings`; seek, scrubber heatmap; ลิงก์ `/app/events` |

---

### B7. Live Stream (Pipeline) — `live-stream` · `/app/live/:pipelineId` · **P0**

| หัวข้อ | รายละเอียด |
|--------|-------------|
| **วัตถุประสงค์** | สตรีมสด pipeline เดียว + bbox AI realtime |
| **ฟังก์ชัน** | `app-media-player` WS canvas; `app-bbox-overlay` (ถ้า `client_bbox_overlay` ON); REC, เวลาเฟรม; เต็มจอ; browser ingest strip; sibling pipeline banner |
| **Nav** | ซ่อน hub header; sidebar highlight **Pipelines** |
| **PPE manual** | กล้อง browser ต้องเปิดหน้านี้ถึงส่ง frame |

**ตรวจ:** ภาพไม่ค้าง &gt; 5s; bbox sync metadata; FPS ใกล้ `target_fps`

---

### B8. Face Monitor — `face-monitor` · `/app/face-monitor` · **P2**

Spec: [face-monitor.md](./screens/face-monitor.md)

| หัวข้อ | รายละเอียด |
|--------|-------------|
| **วัตถุประสงค์** | มอนิเตอร์ face_recognition — สตรีม + log |
| **ฟังก์ชัน** | เลือก pipeline InsightFace; overlay เหมือน Live; log เหตุการณ์ใบหน้า |
| **PPE starter** | ซ่อนจาก sidebar |

---

## C. Tenant — โครงสร้าง & ตั้งค่า (Config)

### C1. กล้อง — รายการ — `cameras-list` · `/app/cameras/list` · **P0**

Spec: [cameras-list.md](./screens/cameras-list.md)

| หัวข้อ | รายละเอียด |
|--------|-------------|
| **วัตถุประสงค์** | จัดการแหล่งวิดีโอ — ลงทะเบียน ทดสอบ เชื่อม pipeline |
| **ฟังก์ชัน** | Grid/table; เพิ่ม/แก้ RTSP, HTTP, HLS, file, browser; preview snapshot; ping; chip → `/app/pipelines?camera_id=`; `is_active`; แก้ URL → แจ้ง `pipelines_stopped` |
| **Dialog** | Camera dialog, preview dialog |

**Deep-link ไป Pipelines:** `?camera_id=`, `?newPipelineCamera=`, `?prefill_algorithm=` — ดู [ไปป์ไลน์-UX-และ-ROI.md](./ไปป์ไลน์-UX-และ-ROI.md)

---

### C2. กล้อง — Health — `cameras-health` · `/app/cameras/health` · **P1**

Spec: [cameras-health.md](./screens/cameras-health.md)

| หัวข้อ | รายละเอียด |
|--------|-------------|
| **วัตถุประสงค์** | NOC heatmap สถานะกล้องทั้งระบบ |
| **ฟังก์ชัน** | สรุป reachability; ระบุกล้องมีปัญหา |

---

### C3. Browser camera ingest — `camera-ingest` · `/app/cameras/ingest/:feedId` · **P2**

Spec: [camera-ingest.md](./screens/camera-ingest.md)

| หัวข้อ | รายละเอียด |
|--------|-------------|
| **วัตถุประสงค์** | ส่งภาพจาก webcam โดยไม่มี app shell |
| **ฟังก์ชัน** | `BrowserCameraIngestComponent` — ใช้คู่กับ pipeline protocol `browser` |

---

### C4. Pipelines — `pipelines` · `/app/pipelines` · **P0 (หัวใจ PPE)**

Spec: [pipelines.md](./screens/pipelines.md)

| หัวข้อ | รายละเอียด |
|--------|-------------|
| **วัตถุประสงค์** | ผูกกล้อง + โมเดล + ai_config; start/stop worker |
| **ฟังก์ชันรายการ** | KPI grid (`app-kpi-grid` + clickable Running/Stopped/Error); table/grid; filters: search, location, ROI, schedule, saved views; bulk start/stop/**duplicate**/delete (สูงสุด 500 id); export CSV/Excel; grid live thumb (4 running, badge LIVE/Snapshot); health batch; start health poll 3s×120s; **`last_error_message`** + Restart; preset dialog → ROI; **`#sharedPipeMenu`** |
| **Dialog 3 ขั้น** | (1) กล้อง+โมเดล+cascade `ai_config.models[]` (2) Alerts — `event_label_mode`, `event_labels`, schedule (3) ROI rect/polygon บน snapshot |
| **Preset PPE** | `POST /pipelines/from-preset` → `th_ppe_core`: person_detection → safety_helmet + `run_only_if_person_detected` |
| **ROI** | ตั้งที่ Pipelines **เท่านั้น** — ไม่มีปุ่ม ROI หน้ากล้อง |

**เอกสารละเอียด:** [ไปป์ไลน์-UX-และ-ROI.md](./ไปป์ไลน์-UX-และ-ROI.md)

**ตรวจ:** สร้างจาก preset; ROI วาดได้; start → running ~30–120s; duplicate สำหรับกล้องที่ 2

---

### C5. สถานที่ — `locations` · `/app/locations` · **P0**

Spec: [locations.md](./screens/locations.md)

| หัวข้อ | รายละเอียด |
|--------|-------------|
| **วัตถุประสงค์** | จัดกลุ่มกล้องตามอาคาร/โซน |
| **ฟังก์ชัน** | CRUD location; ผูกกล้อง; เตรียมแผนชั้นสำหรับ E-Map |

---

### C6. E-Map — `emap` · `/app/locations/:id/map` · **P2**

Spec: [emap.md](./screens/emap.md)

| หัวข้อ | รายละเอียด |
|--------|-------------|
| **วัตถุประสงค์** | วางตำแหน่งกล้องบน floor plan |
| **ฟังก์ชัน** | อัปโหลดแผนชั้น; ลากจุดกล้อง; คลิกพรีวิว/stream |

---

### C7. Algorithm Store — `algorithms` · `/app/algorithms` · **P1**

Spec: [algorithms.md](./screens/algorithms.md)

| หัวข้อ | รายละเอียด |
|--------|-------------|
| **วัตถุประสงค์** | คลังพฤติกรรม AI ~119 algorithms |
| **ฟังก์ชัน** | ค้นหาหมวด (PPE, ไฟ, ใบหน้า); ดู config schema; นับโมเดล match; นำ `algorithm_code` ไป pipeline |

---

### C8. โมเดล AI — `ai-models` · `/app/ai-models` · **P1**

Spec: [ai-models.md](./screens/ai-models.md)

| หัวข้อ | รายละเอียด |
|--------|-------------|
| **วัตถุประสงค์** | น้ำหนัก .pt ระดับบริษัท — อัปโหลด เวอร์ชัน rollback |
| **Guard** | `models:read` / `models:write` |
| **ฟังก์ชัน** | อัปโหลดไม่ทับเดิม; version history; rollback; เลือกตอนสร้าง pipeline |
| **Superadmin** | `?company_id=` จาก company dialog |

---

### C9. ผู้ใช้ — `users` · `/app/users` · **P1**

Spec: [users.md](./screens/users.md)

| หัวข้อ | รายละเอียด |
|--------|-------------|
| **วัตถุประสงค์** | บัญชี tenant — RBAC, บทบาท, สถานะใบหน้า |
| **ฟังก์ชัน** | CRUD user; custom role (`PUT /enterprise/rbac/users/{id}/assignment`); `has_face_enrolled`; superadmin `?company_id=` |

---

### C10. ลงทะเบียนใบหน้า — `face-enroll` · `/app/users/:id/face` · **P2**

Spec: [face-enroll.md](./screens/face-enroll.md)

| หัวข้อ | รายละเอียด |
|--------|-------------|
| **วัตถุประสงค์** | เก็บ embedding 512 สำหรับ InsightFace |
| **ฟังก์ชัน** | ngx-webcam / อัปโหลดภาพ; เขียน `users.face_embedding` |

---

### C11. ข้อมูลบริษัท — `company` · `/app/company` · **P1**

Spec: [company.md](./screens/company.md)

| หัวข้อ | รายละเอียด |
|--------|-------------|
| **วัตถุประสงค์** | ชื่อ โลโก้ ข้อมูลทั่วไป tenant |
| **ฟังก์ชัน** | ฟอร์ม company profile; `UnsavedChangesGuard` |

---

## D. AI Studio (Hub `/app/ai-studio`)

Guard: `aiStudioFeatureGuard` · ซ่อนถ้า `ENABLE_AI_STUDIO=false`

### D1. Playground — `ai-studio-playground` · **P2** (ทีม ops)

Spec: [ai-studio-playground.md](./screens/ai-studio-playground.md)

| ฟังก์ชัน | อัปโหลดภาพ/คลิป; ทดสอบ YOLO/InsightFace ผ่าน worker queue; ดูผล annotate บน volume playground |

### D2. Datasets — `ai-studio-datasets` · **P2**

Spec: [ai-studio-datasets.md](./screens/ai-studio-datasets.md)

| ฟังก์ชัน | สร้าง dataset; อัปโหลดภาพ; รายละเอียด `/datasets/:id`; annotation editor `/annotate/:imageIndex` |

### D3. Training — `ai-studio-training` · **P2**

Spec: [ai-studio-training.md](./screens/ai-studio-training.md)

| ฟังก์ชัน | สร้างงานเทรน YOLO; metrics; resume จาก last.pt; รายละเอียด `/training/:id`; promote → AIModel |

### D4. Drift alerts — `ai-studio-drift-alerts` · **P2**

Spec: [ai-studio-drift-alerts.md](./screens/ai-studio-drift-alerts.md)

| ฟังก์ชัน | แจ้งเตือน model drift; acknowledge / resolve |

**Detail routes (spec แยก):**

| Route | Spec |
|-------|------|
| `/app/ai-studio/datasets/:id` | [ai-studio-dataset-detail.md](./screens/ai-studio-dataset-detail.md) |
| `/app/ai-studio/datasets/:id/annotate/:imageIndex` | [ai-studio-annotation-editor.md](./screens/ai-studio-annotation-editor.md) |
| `/app/ai-studio/training/:id` | [ai-studio-training-detail.md](./screens/ai-studio-training-detail.md) |

---

## E. Settings (Hub `/app/settings`)

Default redirect → `notifications` · Section rail จาก `SettingsNavComponent` (ขึ้นกับ RBAC / feature flags)

### E1. แจ้งเตือน — `settings-notifications` · **P0**

Spec: [settings-notifications.md](./screens/settings-notifications.md)

| ฟังก์ชัน | LINE, Webhook, Telegram, Discord, Email; เปิด/ปิด; ผู้รับอีเมล; **test send** (`POST /settings/test-notification`) |

### E2. AI thresholds — `settings-ai` · **P1**

Spec: [settings-ai.md](./screens/settings-ai.md)

| ฟังก์ชัน | default confidence, NMS, face threshold ระดับบริษัท |

### E3. Security — `settings-security` · **P2**

Spec: [settings-security.md](./screens/settings-security.md)

| ฟังก์ชัน | session idle timeout / warning (ต้อง `settings:write`) |

### E4. Retention — `settings-retention` · **P1**

Spec: [settings-retention.md](./screens/settings-retention.md)

| ฟังก์ชัน | วันเก็บ events, recordings, clips, snapshots, playground, exports, camera_streams, floor_plans → `CompanySetting.retention_policy` |

### E5. Worker inference — `settings-worker` · **P2**

Spec: [settings-worker.md](./screens/settings-worker.md)

| ฟังก์ชัน | reload worker config (ต้อง `models:write`) |

### E6. Enterprise — `settings-enterprise` · **P2**

Spec: [settings-enterprise.md](./screens/settings-enterprise.md)

| ฟังก์ชัน | custom roles, permissions, SSO, quotas (ตามที่เปิด) |

### E7. API Keys — `settings-api-keys` · **P2**

Spec: [settings-api-keys.md](./screens/settings-api-keys.md)

| ฟังก์ชัน | สร้าง/ revoke API key; แสดง secret ครั้งเดียวใน dialog |

### E8. Data exports — `settings-data-exports` · **P2**

Spec: [settings-data-exports.md](./screens/settings-data-exports.md)

| ฟังก์ชัน | ส่งออกข้อมูล batch ตาม enterprise policy |

### E9. Delivery logs — `settings-delivery-logs` · **P2**

Spec: [settings-delivery-logs.md](./screens/settings-delivery-logs.md)

| ฟังก์ชัน | ดู log การส่ง outbound (คู่กับ integration) |

### E10. Data Integration — `settings-integration` · **P2**

Spec: [settings-integration.md](./screens/settings-integration.md)

| ฟังก์ชัน | สร้าง integration endpoint; HTTP/Kafka; media mode; delivery logs + retry |
| **Guard** | `data_integration` feature + `integrations:write` หรือ `settings:write` |

---

## F. Superadmin (Platform)

Layout: `SuperadminLayoutComponent` · Ops บางหน้าใช้ `SuperadminOpsLayoutComponent` (left rail)

### F1. บริษัท — `superadmin-companies` · **P0**

Spec: [superadmin-companies.md](./screens/superadmin-companies.md)

| ฟังก์ชัน | CRUD tenant; manage members → `/app/users?company_id=`; เปิดโมเดล AI → `/app/ai-models?company_id=`; **feature overrides** tri-state (Inherit/On/Off) merge `/system/features` |

### F2. ผู้ใช้ทั้งระบบ — `superadmin-users` · **P1**

Spec: [superadmin-users.md](./screens/superadmin-users.md)

| ฟังก์ชัน | ตาราง + กรองบริษัท/role/ค้นหา; paginator; ไปจัดการใน tenant |

### F3. Global Models — `superadmin-models` · **P0**

Spec: [superadmin-models.md](./screens/superadmin-models.md)

| ฟังก์ชัน | แจกจ่าย `.pt` ข้าม tenant; PPE starter pack; upload + versions |

### F4. Observability — `superadmin-observability` · **P1**

Spec: [superadmin-observability.md](./screens/superadmin-observability.md)

| ฟังก์ชัน | คิว Redis inference/training; สุขภาพ worker |

### F5. Audit Logs — `superadmin-audit` · **P1**

Spec: [superadmin-audit.md](./screens/superadmin-audit.md)

| ฟังก์ชัน | กรอง action/ผู้ใช้/เวลา; compliance trail |

### F6. Feature Flags — `superadmin-flags` · **P2**

Spec: [superadmin-flags.md](./screens/superadmin-flags.md)

| ฟังก์ชัน | สลับ `ENABLE_*` runtime; สอดคล้อง env + `/system/features` |

### F7. System logs — `superadmin-logs` · **P1** (ไม่มีใน Hub)

Spec: [superadmin-logs.md](./screens/superadmin-logs.md)

| ฟังก์ชัน | System health รวม proxy `/health/detailed` |

### F8. Docs hub — `superadmin-docs` · **P2**

Spec: [superadmin-docs.md](./screens/superadmin-docs.md)

| ฟังก์ชัน | iframe เอกสารใน repo (Product Hub, Plan Kanban, architecture, …) |

---

## G. หน้าจอระบบ & Profile

| Route | Spec | ฟังก์ชัน |
|-------|------|----------|
| `/app/profile`, `/superadmin/profile` | [profile.md](./screens/profile.md) | แก้โปรไฟล์ผู้ใช้, รหัสผ่าน |
| `/error/403` | [error-403.md](./screens/error-403.md) | Forbidden |
| `/error/500` | [error-500.md](./screens/error-500.md) | Server error |
| `**` | [error-404.md](./screens/error-404.md) | 404 Not found |

---

## H. UI/UX Standards (ตรวจทุกหน้า P0)

อ้าง [frontend-ui-chrome.md](./frontend-ui-chrome.md) และ checklist §E.3 ใน go-live doc

| # | หัวข้อตรวจ |
|---|-----------|
| H1 | M3 app shell — `.ivap-app-shell`, `.ivap-panel`, ไม่มี cyber-border |
| H2 | Dialog — `ivap-m3-native`, Cancel = `mat-stroked-button`, `APP_M3_DIALOG_DEFAULTS` |
| H3 | Toolbar filter — `ivapField="toolbar"`, paginator = `app-ivap-paginator` |
| H4 | Hybrid motion — `html.ivap-brand-motion`, KPI glow, reduced-motion |
| H5 | ภาษาไทยครบ key หลัก (`th.json`) |
| H6 | Light theme smoke 1 ครั้ง |
| H7 | Skeleton / empty state — ไม่ค้าง loading เงียบ |
| H8 | ไม่ใช้ `window.confirm` — ใช้ `ConfirmDialogComponent` |
| H9 | Media URL — `resolveApiMediaUrl()` สำหรับ snapshot/clip |
| H10 | Toastr เหตุการณ์ — ไม่ซ้ำถล้ำ (ยกเว้น wall/dashboard ตาม design) |
| H11 | Root ไม่ double-padding — `.ivap-page-stack` แทน `p-*` บน root |
| H12 | Panel = `.ivap-panel` + `.ivap-panel-body` (token `--ivap-m3-space-panel`) |
| H13 | Header = `app-page-header` / `app-detail-header` (whitelist ตาม ui-chrome) |
| H14 | Layout OK — ผ่าน `node frontend/scripts/layout-audit.mjs` สำหรับหน้านั้น |

---

## I. Checklist Audit ก่อนทำคู่มือ

ใช้ตารางนี้ระหว่าง walkthrough — คัดลอกไป spreadsheet ได้

### I.1 โฟลว PPE ลูกค้า (P0)

Spec ละเอียด: [`docs/screens/README.md`](./screens/README.md#ppe-p0-tenant-)

| # | หน้าจอ | Spec | ครอบคลุมโฟลว | UX สวย/ชัด | ใช้งานได้ | หมายเหตุ |
|---|--------|------|:-------------:|:----------:|:---------:|----------|
| 1 | `/login` | [login.md](./screens/login.md) | ☐ | ☐ | ☐ | |
| 2 | `/app/locations` | [locations.md](./screens/locations.md) | ☐ | ☐ | ☐ | |
| 3 | `/app/cameras/list` | [cameras-list.md](./screens/cameras-list.md) | ☐ | ☐ | ☐ | ping + snapshot |
| 4 | `/app/pipelines` | [pipelines.md](./screens/pipelines.md) | ☐ | ☐ | ☐ | preset + ROI |
| 5 | `/app/live/:id` | [live-stream.md](./screens/live-stream.md) | ☐ | ☐ | ☐ | bbox + 5 นาที |
| 6 | `/app/events` | [events.md](./screens/events.md) | ☐ | ☐ | ☐ | label head |
| 7 | `/app/settings/notifications` | [settings-notifications.md](./screens/settings-notifications.md) | ☐ | ☐ | ☐ | test ส่งจริง |
| 8 | `/app/dashboard` | [dashboard.md](./screens/dashboard.md) | ☐ | ☐ | ☐ | P1 แนะนำ |

### I.2 ทีมผู้ให้บริการ (P0–P1)

| # | หน้าจอ | Spec | ตรวจแล้ว | หมายเหตุ |
|---|--------|------|:--------:|----------|
| 1 | `/superadmin/companies` | [superadmin-companies.md](./screens/superadmin-companies.md) | ☐ | สร้าง tenant |
| 2 | `/superadmin/models` | [superadmin-models.md](./screens/superadmin-models.md) | ☐ | PPE weights |
| 3 | `/superadmin/observability` | [superadmin-observability.md](./screens/superadmin-observability.md) | ☐ | คิวไม่ค้าง |
| 4 | `/superadmin/audit-logs` | [superadmin-audit.md](./screens/superadmin-audit.md) | ☐ | |

### I.3 ช่องว่าง Product Hub (ควรเพิ่ม snapshot/id)

| Route | แนะนำ id | สถานะ |
|-------|-----------|--------|
| `/login` | `login` | ✅ ใน Hub + [login.md](./screens/login.md) |
| `/` | `landing` | ✅ ใน Hub + [landing.md](./screens/landing.md) |
| `/app/company` | `company` | ✅ Hub + [company.md](./screens/company.md) |
| `/app/cameras/ingest/:id` | `camera-ingest` | ✅ Hub + [camera-ingest.md](./screens/camera-ingest.md) — skip ถ้าไม่มี browser camera |
| `/app/settings/ai` | `settings-ai` | ✅ Hub + [settings-ai.md](./screens/settings-ai.md) |
| `/app/settings/security` | `settings-security` | ✅ Hub + [settings-security.md](./screens/settings-security.md) |
| `/app/ai-studio/datasets/:id` | `ai-studio-dataset-detail` | ✅ spec — Hub ใช้ id list (`ai-studio-datasets`) |
| `/superadmin/logs` | `superadmin-logs` | ✅ Hub + [superadmin-logs.md](./screens/superadmin-logs.md) |
| `/superadmin/docs/*` | `superadmin-docs` | ✅ Hub + [superadmin-docs.md](./screens/superadmin-docs.md) |
| `/app/profile` | `profile` | ✅ Hub + [profile.md](./screens/profile.md) |
| `/error/*`, `**` | error-404/403/500 | ✅ Hub + specs |

---

## J. เอกสารที่เกี่ยวข้อง

| เอกสาร | ใช้เมื่อ |
|--------|----------|
| [Product Hub](./product-hub/ivap-product-overview.html) | Snapshot + hover **51 หน้า** ใน `SCREENS` |
| [Screen specs](./screens/README.md) | รายละเอียดเต็ม — **53 หน้า** |
| [Plan Kanban](./plan-hub/ivap-plan-kanban.html) | สถานะงาน go-live |
| [คู่มือผู้ดูแลระบบ.md](./คู่มือผู้ดูแลระบบ.md) | ขั้นตอน admin ละเอียด |
| [คู่มือลูกค้า-SaaS-PPE.md](./คู่มือลูกค้า-SaaS-PPE.md) | draft มอบลูกค้า — ต่อจาก audit นี้ |
| [runbook-support-SaaS-PPE.md](./runbook-support-SaaS-PPE.md) | incident pipeline/กล้อง |
| [ไปป์ไลน์-UX-และ-ROI.md](./ไปป์ไลน์-UX-และ-ROI.md) | Pipelines เต็ม |
| [gap_analysis.md](../gap_analysis.md) | backlog / ฟีเจอร์ที่ยังไม่ครบ |

---

## K. ขั้นถัดไป (แนะนำ)

1. รัน **smoke อัตโนมัติ:** `docker compose exec api python -m scripts.smoke_go_live --ppe-flow`
2. เติม **snapshot** ที่ขาด (§I.3) แล้วอัปเดต `SCREENS` ใน Product Hub ถ้าต้องการ id ใหม่
3. กรอก checklist §I.1 ด้วยทีม QA + ลูกค้นทดลอง
4. แปลงหมายเหตุ audit → อัปเดต [คู่มือลูกค้า-SaaS-PPE.md](./คู่มือลูกค้า-SaaS-PPE.md) และ Plan Kanban (`kanban-data.json` bump `_version`)
