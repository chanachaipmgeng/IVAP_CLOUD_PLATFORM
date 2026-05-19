# 🔍 Deep Audit: Pipeline WebSocket / Analytics / Model Versioning / Recording

> **สรุป**: ระบบมีพื้นฐานที่ดีมาก — มี WebSocket event routing, DOW×Hour heatmap, model versioning history และ dual-source recording อยู่แล้ว  
> แต่ยังมี **จุดบกพร่อง (bugs)** และ **gap ที่ต้องปิด** ก่อนจะถือว่า production-ready ระดับ enterprise ได้

---

## 1. Pipeline WebSocket — Realtime Status

### ✅ สิ่งที่ทำได้ดีแล้ว

| จุด | รายละเอียด |
|-----|-----------|
| Shared WS connection | `WebSocketService.getSharedCompanyEvents()` ใช้ `shareReplay({bufferSize:1, refCount:true})` — หลาย subscriber แชร์ socket เดียว |
| Client-side pipeline filter | `connectEvents(pipelineId?)` กรองด้วย `filter()` ไม่ต้องเปิด WS ใหม่ต่อ pipeline |
| Reconnect + reload | `wsReconnected$` Subject → pipeline-list reload อัตโนมัติ |
| Exponential backoff | Retry ด้วย `Math.pow(2, retryCount-1) * 1000` cap 30s, max 10 retries |
| Server auth + tenant isolation | `_authenticate_ws()` + `company_id` filter on event channel |

### 🐛 Bugs / ปัญหาที่พบ

#### BUG-WS-1: Pipeline status ไม่ 100% realtime — ยังพึ่ง polling + reload

```
ปัญหา: เมื่อ start/stop pipeline → vision_service.py publish PIPELINE_STARTED/STOPPED
       แต่ pipeline-list.component.ts ยังเรียก loadPipelines() (HTTP reload) ทุกครั้ง
       ที่กด start/stop (line 326, 333) → ทำให้ UI กระพริบ + delay
```

**สาเหตุ:** `startPipeline()` / `stopPipeline()` เรียก `loadPipelines()` ใน `next` callback ทั้งที่ WS event จะมาถึงเช่นกัน → **double update** (HTTP + WS) → race condition

```typescript
// pipeline-list.component.ts:324-335
startPipeline(id: string): void {
    this.pipelineService.start(id).subscribe({
      next: () => { 
        this.toastr.success(...); 
        this.loadPipelines();  // ← ซ้ำกับ WS event ที่กำลังมา
      },
    });
}
```

#### BUG-WS-2: ไม่มี dedicated pipeline status channel — ใช้ events channel รวม

```
ปัญหา: Pipeline status events (PIPELINE_STARTED/STOPPED/ERROR) ถูก publish 
       ไปช่อง ai_vision:events ร่วมกับ detection events ทั้งหมด
       → เมื่อมี detection สูง (เช่น 100+ events/วินาที) → pipeline status 
         อาจมาช้าเพราะ backpressure บน WebSocket
```

#### BUG-WS-3: Worker error ไม่ถูก broadcast กลับ

```
ปัญหา: vision_service.py publish เฉพาะ PIPELINE_STARTED / PIPELINE_STOPPED
       แต่ไม่มีที่ไหน publish PIPELINE_ERROR เมื่อ worker crash
       → Worker ต้อง publish error event เอง (ดูที่ event_consumer) 
         แต่ถ้า worker ตายจริง ๆ → ไม่มี event
       → Health check ทุก 45 วินาที (interval poll) เท่านั้น
```

```typescript
// pipeline-list.component.ts:116-118
interval(45_000)  // polling ทุก 45s ← gap: ถ้า worker crash, UI ไม่รู้จนกว่า 45s
  .pipe(takeUntilDestroyed(this.destroyRef))
  .subscribe(() => this.refreshHealthForRunning(this.pipelines()));
```

#### BUG-WS-4: `shareReplay` ปัญหากับ reconnect

```
ปัญหา: เมื่อ token หมดอายุ → WS close → retry → ใช้ token เก่า (จาก closure)
       resetSharedEventsConnection() มีอยู่แต่ไม่ถูกเรียก auto เมื่อ token refresh
```

### 📋 Gap ที่ต้องปิด

| # | Gap | ระดับ | แนวทาง |
|---|-----|-------|--------|
| G1 | ไม่มี dedicated pipeline status channel | **High** | เพิ่ม Redis channel `ai_vision:pipeline_status` แยกจาก events |
| G2 | ไม่มี `PIPELINE_HEALTH_DEGRADED` จากฝั่ง server | **High** | เพิ่ม background task ตรวจ heartbeat TTL, publish เมื่อ missing |
| G3 | Double update (HTTP + WS) เมื่อ start/stop | **Medium** | ตัด `loadPipelines()` ออก → ให้ WS handle สถานะ, HTTP ให้ toast เท่านั้น |
| G4 | ไม่มี progress stages (queued → starting → running) | **Medium** | เพิ่ม pipeline status enum: `queued`, `starting`, `running`, `stopping`, `stopped`, `error` |
| G5 | WS health indicator ไม่แสดง latency/rtt | **Low** | เพิ่ม ping/pong heartbeat ระหว่าง client-server |

---

## 2. Deep Analytics (Heatmap / พฤติกรรมในร้าน)

### ✅ สิ่งที่ทำได้ดีแล้ว

| จุด | รายละเอียด |
|-----|-----------|
| DOW × Hour Heatmap | มี `get_events_by_dow_hour_payload()` พร้อม timezone support (PostgreSQL `timezone()`) |
| Multi-timezone | `normalize_heatmap_timezone()` ตรวจ IANA timezone + ส่ง browser timezone อัตโนมัติ |
| 7 chart types | Trend line, Pie (type/status), Radar, DOW×Hour Heatmap, Horizontal Bar, Stacked Area |
| Export ครบ | PDF (chart snapshot), PNG (individual), Excel (multi-sheet workbook) |
| Redis cache | Dashboard aggregates มี cache พร้อม configurable TTL |
| Parallel queries | `asyncio.gather()` สำหรับ 5 aggregate queries |

### 🐛 Bugs / ปัญหาที่พบ

#### BUG-AN-1: Stacked Area Chart ใช้ ratio ประมาณ → ข้อมูลผิด

```typescript
// analytics.component.ts:620-644
private buildStackedAreaChart(dailyData: EventsByDay[], typeData: EventsByType[]): void {
    const totalsByType = typeData.reduce((acc, d) => acc + d.count, 0) || 1;
    const series = typeData.map((et, i) => {
      const ratio = et.count / totalsByType;
      return {
        data: dailyData.map((d) => Math.round(d.count * ratio)),  // ← BUG! ประมาณค่า
        // ไม่ใช่ข้อมูลจริง — daily breakdown per type ไม่มีใน API
      };
    });
}
```

**ปัญหา**: ใช้ overall ratio คูณ daily total → ข้อมูลผิดทุกวัน เพราะ distribution ไม่สม่ำเสมอ  
**ต้องการ**: API ต้องคืน `events_by_day_and_type` (GROUP BY date, event_type)

#### BUG-AN-2: Heatmap ไม่มี spatial heatmap จริง ๆ (กล้อง/พื้นที่ร้าน)

```
ปัญหา: "Heatmap" ในระบบปัจจุบัน = DOW × Hour temporal heatmap เท่านั้น
       ไม่ใช่ spatial heatmap (ตำแหน่งที่ detect ภายในเฟรม / แผนผังร้าน)
       → ไม่มี "พฤติกรรมในร้าน" จริง
```

#### BUG-AN-3: ไม่มี API สำหรับ realtime analytics update

```
ปัญหา: Analytics ใช้ HTTP GET + manual reload เท่านั้น
       ไม่มี WebSocket push สำหรับ live counter / live heatmap
```

### 📋 Gap ที่ต้องปิด — Analytics

| # | Gap | ระดับ | แนวทาง |
|---|-----|-------|--------|
| G6 | ไม่มี `events_by_day_and_type` API | **High** | เพิ่ม GROUP BY (date, event_type) ใน dashboard_service → fix stacked area |
| G7 | ไม่มี Spatial Heatmap | **High** | ต้องเก็บ bounding box centroid ใน event payload → aggregate เป็น grid |
| G8 | ไม่มี foot traffic / dwell time analytics | **High** | Worker ต้อง track objects ข้าม frame → คำนวณ dwell time |
| G9 | ไม่มี per-camera analytics breakdown | **Medium** | เพิ่ม GROUP BY camera_id ใน dashboard queries |
| G10 | ไม่มี per-location aggregate | **Medium** | JOIN Camera → Location → GROUP BY location_id |
| G11 | ไม่มี realtime analytics via WS | **Low** | เพิ่ม running counter ที่ push ผ่าน events channel |

---

## 3. Model Versioning + Rollback

### ✅ สิ่งที่ทำได้ดีแล้ว

| จุด | รายละเอียด |
|-----|-----------|
| Version history tracking | `ai_model_versioning.py` → `append_previous_file_path_on_change()` เก็บ `config.previous_file_paths[]` |
| API for versions | `GET /ai-models/{id}/versions` → คืน `AIModelVersionsResponse` (current + previous paths) |
| Upload unique filename | `upload_global_model_weight()` ใส่ UUID prefix → ไม่ทับของเดิม |
| Max history cap | `_MAX_PREVIOUS = 20` → จำกัดไม่ให้ config โตไม่มีจำกัด |
| Frontend service | `AIModelService.getVersions()` + `uploadWeight()` พร้อมใช้งาน |

### 🐛 Bugs / ปัญหาที่พบ

#### BUG-MV-1: ไม่มี Rollback API endpoint

```python
# ai_model_versioning.py — มีแค่ append history
# ❌ ไม่มี rollback_to_version() function
# ❌ ไม่มี endpoint POST /ai-models/{id}/rollback
```

**ปัญหา**: มี version history แต่ **ไม่สามารถ rollback กลับได้จริง** — ต้อง update `file_path` ด้วยมือผ่าน PUT  

#### BUG-MV-2: ไม่ตรวจสอบว่าไฟล์เก่ายังอยู่บนดิสก์

```python
# get_ai_model_versions() คืน previous_file_paths จาก config เท่านั้น
# ไม่ตรวจ os.path.isfile() → อาจแสดงไฟล์ที่ถูกลบไปแล้ว
```

#### BUG-MV-3: ไม่มี version label / timestamp

```python
# previous_file_paths เป็น list[str] เท่านั้น (เฉพาะ path)
# ไม่เก็บ: version label, เวลาที่เปลี่ยน, ผู้เปลี่ยน, ขนาดไฟล์
```

#### BUG-MV-4: UI ไม่มี rollback button

```typescript
// company-ai-models.component.ts — ไม่มีปุ่ม rollback
// ai-model-dialog.component — ไม่แสดง version history
// ผู้ใช้ต้อง manual edit file_path เพื่อ rollback
```

#### BUG-MV-5: Pipeline ที่กำลัง running ไม่ถูก restart เมื่อ model เปลี่ยน

```python
# update_ai_model() ใน camera_service.py อัปเดต DB อย่างเดียว
# ❌ ไม่มีการ stop → re-start pipeline ที่ใช้ model นี้อยู่
# → Worker ยังใช้ model เก่าจนกว่าจะ restart pipeline ด้วยมือ
```

### 📋 Gap ที่ต้องปิด — Model Versioning

| # | Gap | ระดับ | แนวทาง |
|---|-----|-------|--------|
| G12 | ไม่มี Rollback API | **Critical** | เพิ่ม `POST /ai-models/{id}/rollback` + `rollback_to_version()` |
| G13 | ไม่เก็บ version metadata | **High** | เปลี่ยน `previous_file_paths: list[str]` → `list[{path, label, changed_at, changed_by, size_bytes}]` |
| G14 | ไม่ตรวจไฟล์ยังอยู่บนดิสก์ | **High** | เพิ่ม `file_exists` flag ใน versions response |
| G15 | UI ไม่มี version history panel + rollback button | **High** | เพิ่ม version list ใน dialog + ปุ่ม "Rollback to this version" |
| G16 | Pipeline ไม่ auto-restart เมื่อ model เปลี่ยน | **Medium** | เพิ่ม logic: find running pipelines → auto restart |
| G17 | ไม่มี diff / compare ระหว่าง versions | **Low** | แสดง performance comparison (avg_confidence / events count) |

---

## 4. Enterprise Recording (DB-only, ไม่พึ่งดิสก์)

### ✅ สิ่งที่ทำได้ดีแล้ว

| จุด | รายละเอียด |
|-----|-----------|
| Dual source mode | `source` parameter: `all` / `db` / `filesystem` |
| DB-only fast path | `source=db` → SQL `LIMIT/OFFSET` ตรงจาก `events` table, **ไม่สแกนดิสก์** |
| Redis page cache | Cache per-page (รวม skip/limit) TTL 30s → ลด load ซ้ำ |
| Dedup logic | `seen_paths` set → ไม่แสดงรายการซ้ำระหว่าง filesystem + event |
| Pagination | `skip` / `limit` — frontend paginator พร้อมใช้งาน |
| Source toggle | Frontend มี `recordingsSource` signal (`all` / `db` / `filesystem`) |

### 🐛 Bugs / ปัญหาที่พบ

#### BUG-REC-1: `source=all` ยังโหลดทั้งหมดก่อน paginate (ไม่ scale)

```python
# cameras.py:400-500 — Combined path
light: list[...] = []  # โหลดทุกแถวเข้า memory ก่อน

# ...filesystem scan...
# ...event query (ไม่มี LIMIT!)...

light.sort(...)           # sort ทั้งหมดใน memory
total = len(light)        # total = จำนวนทั้งหมด
page = light[skip:skip+limit]  # ← Python slice, ไม่ใช่ SQL OFFSET
```

**ปัญหา**: เมื่อมี events + ไฟล์รวมเป็นหมื่น → โหลดทุกแถวเข้า memory → sort ใน Python → ช้ามาก  
**Enterprise ต้อง**: ใช้ `source=db` เท่านั้น (ซึ่งใช้ SQL pagination ได้ดี)

#### BUG-REC-2: `source=all` event query ไม่มี LIMIT

```python
# cameras.py:444-451
ev_stmt = (
    select(Event.id, Event.clip_url, Event.created_at, Event.event_type)
    .where(...)
    .order_by(Event.created_at)
    # ❌ ไม่มี .limit() — ดึงทุก event ที่มี clip_url ในวันนั้น
)
```

**ปัญหา**: ถ้ามี events พันรายการ/วัน → ดึงทั้งหมดเข้า memory

#### BUG-REC-3: `os.scandir()` blocking ใน async endpoint

```python
# cameras.py:419
with os.scandir(target_dir) as it:  # ← blocking I/O ใน async context!
    for entry in it:
```

**ปัญหา**: `os.scandir()` เป็น synchronous file I/O → block event loop → ทำให้ request อื่นช้าลง

#### BUG-REC-4: ไม่มี Recording metadata table

```
ปัญหา: Recordings ไม่มี dedicated table ใน DB
       อ้างอิง Event.clip_url อย่างเดียว
       → ไม่มี: duration, resolution, codec, bitrate
       → ไม่สามารถ query recordings โดยไม่มี event ได้
       → Continuous recording (ไม่ใช่ event-triggered) ไม่มีดัชนี
```

#### BUG-REC-5: `os.path.getsize()` ทุกแถว — N+1 disk I/O

```python
# cameras.py:376-379 (db path) & 466-467 (combined path)
if disk and os.path.isfile(disk):   # ← blocking I/O ต่อแถว!
    size_b = os.path.getsize(disk)  # ← อีก 1 syscall ต่อแถว!
```

**ปัญหา**: สำหรับ 100 clips = 200 blocking syscalls ใน async endpoint

### 📋 Gap ที่ต้องปิด — Recording

| # | Gap | ระดับ | แนวทาง |
|---|-----|-------|--------|
| G18 | `source=all` ไม่ scale (memory + no SQL pagination) | **Critical** | Deprecate `all` mode; default → `db` |
| G19 | ไม่มี Recording table | **High** | สร้าง `recordings` table: `id, camera_id, company_id, file_path, start_time, end_time, duration_s, size_bytes, codec, created_at` |
| G20 | `os.scandir()` / `os.path.getsize()` blocking ใน async | **High** | ใช้ `asyncio.to_thread()` หรือย้ายเป็น background index |
| G21 | ไม่มี background clip indexer | **Medium** | Worker ที่ scan + insert เข้า `recordings` table เป็น batch |
| G22 | cache TTL 30s อาจเก่า สำหรับ live recording | **Medium** | เพิ่ม cache invalidation เมื่อ event ใหม่เข้ามา |
| G23 | ไม่มี clip lifecycle management | **Low** | Retention policy: auto-archive → S3 → delete หลัง N วัน |

---

## 🎯 Priority Matrix — สรุปลำดับความสำคัญ

```mermaid
quadrantChart
    title Priority vs Effort
    x-axis Low Effort --> High Effort
    y-axis Low Priority --> High Priority
    quadrant-1 "Do Now"
    quadrant-2 "Plan & Build"
    quadrant-3 "Quick Wins"
    quadrant-4 "Backlog"
    "G3 Remove double update": [0.2, 0.7]
    "G12 Rollback API": [0.35, 0.95]
    "G15 Rollback UI": [0.4, 0.85]
    "G6 events_by_day_type API": [0.3, 0.8]
    "G1 Dedicated WS channel": [0.5, 0.85]
    "G18 Deprecate source=all": [0.15, 0.9]
    "G19 Recording table": [0.7, 0.85]
    "G7 Spatial Heatmap": [0.85, 0.75]
    "G8 Dwell Time": [0.9, 0.7]
    "G20 async disk I/O": [0.3, 0.6]
    "G13 Version metadata": [0.35, 0.65]
    "G14 File exists check": [0.2, 0.55]
    "G2 Health degraded event": [0.45, 0.7]
```

### 🏁 แนะนำลำดับ Implementation

| Phase | ทำอะไร | Bug/Gap ที่ปิด | ประมาณเวลา |
|-------|--------|---------------|------------|
| **P0 — Quick Fixes** | ตัด double update, deprecate `source=all`, fix stacked area | BUG-WS-1, BUG-REC-1, BUG-AN-1 | 1-2 วัน |
| **P1 — Model Rollback** | สร้าง rollback API + version metadata + UI panel | BUG-MV-1~5, G12-G16 | 3-4 วัน |
| **P2 — WS Pipeline Channel** | Dedicated pipeline status channel + progress stages | BUG-WS-2~3, G1-G2, G4 | 2-3 วัน |
| **P3 — Recording DB** | สร้าง `recordings` table + background indexer + async I/O | BUG-REC-2~5, G19-G21 | 4-5 วัน |
| **P4 — Deep Analytics** | `events_by_day_and_type` API + per-camera breakdown | G6, G9, G10 | 2-3 วัน |
| **P5 — Spatial Analytics** | Bounding box storage + spatial heatmap + dwell time | G7, G8 | 5-7 วัน |

---

## 📁 ไฟล์ที่เกี่ยวข้อง

| ระบบ | Backend | Frontend |
|------|---------|----------|
| WebSocket | [websockets.py](file:///d:/Project/myProject/AI_VISION/backend/app/api/v1/endpoints/websockets.py), [redis_service.py](file:///d:/Project/myProject/AI_VISION/backend/app/services/redis_service.py), [vision_service.py](file:///d:/Project/myProject/AI_VISION/backend/app/services/vision_service.py) | [websocket.service.ts](file:///d:/Project/myProject/AI_VISION/frontend/src/app/core/services/websocket.service.ts), [pipeline-list.component.ts](file:///d:/Project/myProject/AI_VISION/frontend/src/app/features/pipelines/pipeline-list.component.ts) |
| Analytics | [dashboard_service.py](file:///d:/Project/myProject/AI_VISION/backend/app/services/dashboard_service.py), [dashboard.py](file:///d:/Project/myProject/AI_VISION/backend/app/api/v1/endpoints/dashboard.py) | [analytics.component.ts](file:///d:/Project/myProject/AI_VISION/frontend/src/app/features/analytics/analytics.component.ts) |
| Model Versioning | [ai_model_versioning.py](file:///d:/Project/myProject/AI_VISION/backend/app/services/ai_model_versioning.py), [ai_models.py](file:///d:/Project/myProject/AI_VISION/backend/app/api/v1/endpoints/ai_models.py), [camera_service.py](file:///d:/Project/myProject/AI_VISION/backend/app/services/camera_service.py) | [ai-model.service.ts](file:///d:/Project/myProject/AI_VISION/frontend/src/app/core/services/ai-model.service.ts), [company-ai-models.component.ts](file:///d:/Project/myProject/AI_VISION/frontend/src/app/features/ai-models/company-ai-models.component.ts) |
| Recording | [cameras.py](file:///d:/Project/myProject/AI_VISION/backend/app/api/v1/endpoints/cameras.py), [vision_schema.py](file:///d:/Project/myProject/AI_VISION/backend/app/schemas/vision_schema.py) | [camera.service.ts](file:///d:/Project/myProject/AI_VISION/frontend/src/app/core/services/camera.service.ts), [playback.component.ts](file:///d:/Project/myProject/AI_VISION/frontend/src/app/features/playback/playback.component.ts) |
