# 🔍 AI Vision Platform — System Architecture Analysis
> วิเคราะห์ ณ วันที่: 2026-04-20 | ทีม: AI Vision Platform

---

## ภาพรวมสถาปัตยกรรม

```
┌──────────────────────────────────────────────────────────────────┐
│                        FRONTEND (Angular 17+)                    │
│  Features: Dashboard · Playback · Video Wall · Pipelines ·       │
│            Events · Live Stream · Analytics · AI Studio ·        │
│            Cameras · Users · Face Monitor · Settings             │
├──────────────────────────────────────────────────────────────────┤
│              HTTP REST  +  WebSocket (WS)                        │
├──────────────────────────────────────────────────────────────────┤
│                    BACKEND (FastAPI + Python)                     │
│  API v1: cameras · pipelines · events · dashboard · auth ·       │
│          websockets · ai_studio · users · settings               │
│  Services: camera · event · dashboard · vision · notification    │
├──────────────────────────────────────────────────────────────────┤
│  PostgreSQL (async SQLAlchemy)  +  Redis (Queue + Cache + WS)    │
├──────────────────────────────────────────────────────────────────┤
│             AI Worker (GPU/CPU) — Inference Engine               │
└──────────────────────────────────────────────────────────────────┘
```

---

## 🟢 จุดแข็งที่ระบบทำได้ดีแล้ว

| ด้าน | สิ่งที่ดี |
|------|-----------|
| **Frontend Architecture** | Angular Signals + computed() ทำ reactive state ได้ดี ไม่มี memory leak จาก DestroyRef |
| **WebSocket** | `shareReplay` + `refCount` ทำให้ Events WS เป็น single connection ต่อแอป |
| **Dashboard** | Auto-refresh 60s + Redis cache บน aggregates ลด DB load |
| **Playback API** | รวม filesystem chunks + event clips เรียงตามเวลา มี pagination |
| **Video Wall** | บันทึก slot config ลง `localStorage` ทำให้กู้คืนได้หลัง refresh |
| **Security** | Rate limiting (slowAPI), Security headers middleware, JWT auth บน WS |
| **Backend Infra** | Prometheus metrics, structured logging, health check endpoints |
| **Camera Preview** | Redis-backed session สำหรับ preview ก่อน register กล้อง |

---

## 🔴 ปัญหาเร่งด่วนที่ต้องแก้

### 1. Pipeline `delete` ทำงานผิด — ใช้ `update(is_active:false)` แทนการลบจริง

**ไฟล์:** `pipeline-list.component.ts:161`
```typescript
// ❌ ปัจจุบัน: ไม่มี DELETE endpoint ถูกเรียก
this.pipelineService.update(id, { is_active: false } as any)

// ✅ ควรเป็น: เรียก DELETE /pipelines/{id} จริง
this.pipelineService.delete(id).subscribe(...)
```
**ผลกระทบ:** Pipeline ที่ "ลบ" ยังคงอยู่ใน DB ทำให้ Worker อาจรับคำสั่งซ้ำ

---

### 2. `PipelineService` ไม่มี `delete()` method

**ไฟล์:** `backend/app/api/v1/endpoints/pipelines.py` — ไม่มี DELETE endpoint  
**ไฟล์:** `frontend/src/app/core/services/pipeline.service.ts` — ขาด `delete()` method  
**ต้องเพิ่ม:** DELETE `/pipelines/{id}` ทั้งฝั่ง backend และ frontend service

---

### 3. Pipeline `status` ไม่ sync แบบ real-time

**ปัจจุบัน:** Pipeline list โหลดครั้งเดียวตอน `ngOnInit()` — ไม่มี auto-refresh  
**ปัญหา:** เมื่อ Worker หยุด/เริ่ม pipeline สถานะจะไม่อัพเดทโดยอัตโนมัติ  
**แนวทางแก้:** ติดตาม `PIPELINE_*` events จาก WebSocket เพื่อ update สถานะ

---

### 4. WebSocket `/events` ยอมรับ connection ก่อน check Redis

**ไฟล์:** `backend/app/api/v1/endpoints/websockets.py:200`
```python
# ❌ ปัจจุบัน: accept() ก่อน ตรวจ redis_client
await websocket.accept()
redis_client = getattr(websocket.app.state, "redis", None)
if redis_client is None:
    await websocket.close(code=4002, ...)  # ปิดหลัง accept แล้ว
```
**ควรตรวจ redis ก่อน accept() เสมอ** (เหมือน /stream/ endpoint)

---

### 5. Playback — ประสิทธิภาพ `getRecordings()` ต่ำเมื่อมีไฟล์จำนวนมาก

**ไฟล์:** `backend/app/api/v1/endpoints/cameras.py:266-329`  
- `os.listdir()` + manual sort ทุก request ไม่มี caching
- Pagination ทำ **หลัง** รวม+เรียงรายการทั้งหมดใน memory (`rows[skip:skip+limit]`)
- ไฟล์ filesystem chunk ไม่วัด `duration_seconds` จริง (กำหนดเป็น None)

---

## 🟡 ปัญหาระดับกลางที่ควรปรับปรุง

### 6. Dashboard — `cameraProgressPct` คำนวณผิดตรรกะ

**ไฟล์:** `dashboard.component.ts:81-83`
```typescript
// ❌ ตรรกะผิด: summary.active_cameras / cameras.length × 100
// active_cameras มาจาก DB query แต่ cameras.length คือผลจาก /cameras API
// ถ้า pagination limit ต่างกันจะได้ค่าผิด
cameraProgressPct = computed(() => {
  const total = this.cameras().length;  // จำนวนที่ API ส่งกลับ (อาจไม่ครบ)
  return total > 0 ? Math.round((this.cameraCount() / total) * 100) : 0;
});
```

---

### 7. Video Wall — รองรับแค่ 4 slots แบบ hardcode

**ไฟล์:** `video-wall.component.ts:82`
```typescript
slotIds = signal<string[]>(['', '', '', '']);  // hardcode 4 slots เท่านั้น
```
- ไม่มี UI เปลี่ยน layout (1×1, 2×2, 3×3, 2×3)
- `restoreSlots()` reject array ที่ length !== 4 ทำให้ config เดิมหายถ้าเคย save 6 slots

---

### 8. `deletePipeline()` ขาด guard สำหรับ running pipeline

**ไฟล์:** `pipeline-list.component.ts:148-166`  
ผู้ใช้สามารถ "ลบ" pipeline ที่ status=`running` ได้โดยไม่มี warning ว่า Worker จะยังทำงานอยู่

---

### 9. Event Consumer — ไม่มี dead letter queue

**ไฟล์:** `backend/app/services/event_consumer.py`  
ถ้า event processing ล้มเหลว (DB error) event จะหายไปโดยไม่มีการ retry หรือ log แบบ structured

---

### 10. `list_cameras()` ไม่ support pagination

**ไฟล์:** `backend/app/api/v1/endpoints/cameras.py:85-91`
```python
# ❌ คืน list ทั้งหมด — ถ้ามีกล้อง 1000 ตัวจะส่งข้อมูลทั้งหมดในครั้งเดียว
async def list_cameras(...):
    return await camera_service.list_cameras(db, _resolve(current_user, company_id))
```

---

### 11. WebSocket Retry — ไม่มี max retry limit

**ไฟล์:** `websocket.service.ts:51-58`
```typescript
retry({
  delay: (error, retryCount) => {
    const delayMs = Math.min(Math.pow(2, retryCount - 1) * 1000, 30000);
    return timer(delayMs);
  }
})
// ❌ retry ไม่จำกัดจำนวนครั้ง — ถ้า server down จะ retry ตลอดไป
// ✅ ควรเพิ่ม count: MAX_RETRIES หรือ reset เมื่อ manual disconnect
```

---

### 12. Playback — ไม่รองรับ keyboard shortcuts

**ไฟล์:** `playback.component.html`  
ขาด: Space (play/pause), ←→ (skip), F (fullscreen) — ต้องคลิกปุ่มเท่านั้น

---

## 🔵 Feature ที่ขาดและควรเพิ่ม

### F1. Playback — Timeline Heatmap / Calendar View
แสดงวันที่มีการบันทึกด้วยสี (heat) บน calendar เพื่อให้เลือกวันที่มี footage ได้เร็วกว่า

### F2. Playback — Thumbnail Preview บน Scrubber
เมื่อ hover บน seek bar ควรแสดง thumbnail ของเฟรมนั้น (เหมือน YouTube)

### F3. Dashboard — Live Counter Widget
แสดงจำนวน pending events แบบ real-time ผ่าน WebSocket แทนการ poll ทุก 60s

### F4. Pipeline — Scheduler / Time-window Config
`ai_config` รองรับ `schedule` และ **Pipeline dialog ขั้น 3 (Alerts & schedule)** ตั้งวัน/เวลาได้; นอกจากนี้ยังมี **`event_label_mode` / `event_labels`** กรอง class วัตถุ (PPE) ก่อน `should_trigger_event` ฝั่ง worker

### F5. Camera — Status Indicator (Online/Offline)
ไม่มีการแสดงสถานะ RTSP stream ว่า online หรือ offline ใน camera list

### F6. Events — Bulk Action (Mark All as Handled)
ผู้ใช้ต้องจัดการทีละ event — ควรมี checkbox + bulk update

### F7. Analytics — Export ข้อมูลเป็น Excel/CSV
`export.service.ts` มีอยู่แล้วแต่ยังไม่ถูก integrate กับหน้า Analytics

### F8. Notification — Push / LINE / Email Alert
`notification_service.py` + `notification_providers.py` มีอยู่แล้วแต่ยังไม่มี UI ตั้งค่า  
ควรให้ Settings page configure webhook URL, LINE token

### F9. Video Wall — Multi-layout Grid
เพิ่ม layout options: 1×1, 2×2, 3×3, 1+5 (featured + thumbnails)

### F10. Playback — Clip-to-Clip Navigation
Auto-play ไปยัง clip ถัดไปในรายการเมื่อ clip ปัจจุบันจบ

---

## 📊 สรุปลำดับความสำคัญ

| ลำดับ | Issue | ประเภท | ผลกระทบ |
|-------|-------|--------|---------|
| 🔴 1 | Pipeline delete ผิด logic | Bug | Data integrity |
| 🔴 2 | ไม่มี Pipeline DELETE endpoint | Missing | Functionality |
| 🔴 3 | WS `/events` accept ก่อน redis check | Bug | Stability |
| 🟡 4 | Pipeline status ไม่ realtime | Enhancement | UX |
| 🟡 5 | Playback paginate หลัง load ทั้งหมด | Performance | Scalability |
| 🟡 6 | cameraProgressPct ตรรกะผิด | Bug | Dashboard accuracy |
| 🟡 7 | Camera list ไม่มี pagination | Performance | Scalability |
| 🟡 8 | WS retry ไม่มี limit | Stability | Resource |
| 🔵 9 | Keyboard shortcuts playback | Feature | UX |
| 🔵 10 | Pipeline scheduler UI | Feature | Functionality |
| 🔵 11 | Notification settings UI | Feature | Operations |
| 🔵 12 | Bulk event actions | Feature | Operator UX |

---

## 🛠️ แผนการดำเนินงานที่แนะนำ

### Phase 1: Critical Fixes (1-2 วัน)
1. เพิ่ม `DELETE /pipelines/{id}` backend + frontend service + component
2. แก้ WebSocket `/events` ให้ตรวจ redis ก่อน accept
3. แก้ `cameraProgressPct` ให้ใช้ `summary.active_cameras` เทียบกับ total count จาก server

### Phase 2: Performance & Stability (2-3 วัน)
4. เพิ่ม `skip`/`limit` pagination ให้ `list_cameras` + `list_pipelines`
5. Cache recordings list ด้วย Redis (TTL 30s) ใน `get_camera_recordings`
6. เพิ่ม `count` (max retries) บน WebSocket retry config

### Phase 3: Real-time & UX Improvements (3-5 วัน)
7. Pipeline list — subscribe WS `PIPELINE_*` events เพื่อ update status real-time
8. Dashboard — เพิ่ม real-time pending event counter จาก WS
9. Playback — keyboard shortcuts (Space, ←→, F)
10. Playback — auto-play next clip

### Phase 4: New Features (1-2 สัปดาห์)
11. Pipeline Scheduler UI (Time-window config)
12. Notification Settings UI (webhook, LINE, email)
13. Video Wall multi-layout grid
14. Events bulk actions (checkbox + bulk update)
15. Camera status indicator (online/offline)

---

## 🏗️ API Endpoint Summary (ปัจจุบัน)

| Method | Path | Notes |
|--------|------|-------|
| GET | `/api/v1/cameras` | ❌ ไม่มี pagination |
| POST | `/api/v1/cameras` | ✅ |
| PUT | `/api/v1/cameras/{id}` | ✅ |
| DELETE | `/api/v1/cameras/{id}` | ✅ |
| GET | `/api/v1/cameras/{id}/recordings` | ⚠️ sort ใน memory |
| POST | `/api/v1/cameras/preview/start` | ✅ rate limited |
| GET | `/api/v1/pipelines` | ❌ ไม่มี pagination |
| POST | `/api/v1/pipelines` | ✅ |
| PUT | `/api/v1/pipelines/{id}` | ✅ |
| **❌ MISSING** | `DELETE /api/v1/pipelines/{id}` | ต้องเพิ่ม |
| POST | `/api/v1/pipelines/{id}/start` | ✅ |
| POST | `/api/v1/pipelines/{id}/stop` | ✅ |
| GET | `/api/v1/dashboard/aggregates` | ✅ Redis cached |
| GET | `/api/v1/events` | ✅ filtered + paginated |
| WS | `/ws/stream/{pipeline_id}` | ✅ auth check ก่อน accept |
| WS | `/ws/events` | ⚠️ accept ก่อน redis check |
| WS | `/ws/camera-preview/{session_id}` | ✅ |
| WS | `/ws/browser-ingest/{feed_id}` | ✅ |
