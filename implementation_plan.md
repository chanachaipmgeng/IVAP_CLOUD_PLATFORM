# AI Vision Platform — API & UX/UI Improvement Plan

> **Audit date:** 2026-04-25 | Based on deep review of backend endpoints, frontend components, services, and existing gap analysis

---

## สรุปภาพรวม

จากการตรวจสอบโค้ดทั้ง Backend (FastAPI) และ Frontend (Angular 21) อย่างละเอียด พบ **5 แกนหลัก** ที่ควรปรับปรุง:

| แกน | จำนวนรายการ | ผลกระทบ |
|-----|------------|---------|
| 🔧 API Optimization | 6 | ลด latency, ลด memory, เพิ่ม scalability |
| 🎨 UX/UI Enhancement | 8 | ใช้งานง่ายขึ้น, สวยงามขึ้น |
| 🔄 Code Deduplication | 4 | ลดความซ้ำซ้อน, บำรุงรักษาง่าย |
| ✨ Visual Polish | 5 | ความสวยงามและ consistency |
| 🆕 New Features | 4 | ความสมบูรณ์ของระบบ |

---

## 1. 🔧 API Optimization (Backend)

### 1.1 `_resolve()` Helper ซ้ำซ้อนทุก Endpoint File

> [!WARNING]
> ฟังก์ชัน `_resolve(user, company_id)` ถูกเขียนซ้ำใน **ทุกไฟล์ endpoint** (cameras.py, pipelines.py, events.py, dashboard.py) ด้วย logic เดียวกัน

**ปัจจุบัน:** Copy-paste ใน 5+ ไฟล์
**แนวทาง:** ย้ายไปเป็น utility function ใน `app/core/dependencies.py` หรือสร้าง `resolve_tenant_id()` dependency

| Priority | Effort | Impact |
|----------|--------|--------|
| P1 | 0.5d | ลดโค้ดซ้ำ ~30 บรรทัด, ป้องกัน bug จากการแก้ไขไม่ครบ |

---

### 1.2 Recordings API — ยังโหลด filesystem ทั้งหมดใน Memory

> [!IMPORTANT]
> `get_camera_recordings` ใน [cameras.py](file:///d:/Project/myProject/AI_VISION/backend/app/api/v1/endpoints/cameras.py#L279-L460) สร้าง `light[]` list ทั้งหมดก่อน sort แล้ว slice ด้วย `light[skip:skip+limit]`

**ปัญหา:** เมื่อมีคลิปเป็นพัน ๆ ไฟล์ จะกินหน่วยความจำ
**แนวทาง:**
- **DB events:** ใช้ `LIMIT/OFFSET` ตรง ๆ จาก SQL query (มี `order_by` อยู่แล้ว)
- **Filesystem:** ใช้ `os.scandir()` + `heapq.nsmallest()` แทนการ sort ทั้ง list
- **Cache:** มี Redis cache TTL 30s ต่อหน้าอยู่แล้ว ✅ — แต่ยังต้อง build `light[]` ทั้งหมดก่อน cache miss

| Priority | Effort | Impact |
|----------|--------|--------|
| P1 | 1-2d | ลด memory ได้ 80%+ สำหรับ tenant ที่มีคลิปเยอะ |

---

### 1.3 Dashboard Aggregates — Sequential Queries

**ปัจจุบัน:** [dashboard_service.py](file:///d:/Project/myProject/AI_VISION/backend/app/services/dashboard_service.py#L210-L303) เรียก 5 query ต่อเนื่อง (summary → by_day → by_type → by_status → dow_hour)
**แนวทาง:** ใช้ `asyncio.gather()` รัน query แบบขนาน — ลด latency ~40-60%

```python
summary, by_day, by_type, by_status, by_dow = await asyncio.gather(
    get_summary_payload(db, ...),
    get_events_by_day_payload(db, ...),
    get_events_by_type_payload(db, ...),
    get_events_by_status_payload(db, ...),
    get_events_by_dow_hour_payload(db, ...),
)
```

> [!NOTE]
> ต้องตรวจสอบว่า SQLAlchemy AsyncSession รองรับ concurrent queries จาก session เดียวกันหรือไม่ — อาจต้องสร้าง session แยกต่อ query

| Priority | Effort | Impact |
|----------|--------|--------|
| P2 | 1d | ลด response time ของ Dashboard/Analytics ~40% |

---

### 1.4 Pipeline Health — N+1 Request Problem (Frontend)

**ปัจจุบัน:** [pipeline-list.component.ts](file:///d:/Project/myProject/AI_VISION/frontend/src/app/features/pipelines/pipeline-list.component.ts#L244-L271) เรียก `GET /pipelines/{id}/health` **แยกทุก running pipeline** ด้วย `forkJoin`
**แนวทาง:** สร้าง **Batch Health API** — `GET /pipelines/health?ids=id1,id2,id3` คืน health ทั้งหมดในรอบเดียว

| Priority | Effort | Impact |
|----------|--------|--------|
| P2 | 1d | ลด HTTP requests จาก N → 1 ต่อ poll cycle |

---

### 1.5 Dashboard Sub-endpoints ซ้ำซ้อนกับ Aggregates

**ปัจจุบัน:** [dashboard.py](file:///d:/Project/myProject/AI_VISION/backend/app/api/v1/endpoints/dashboard.py) มีทั้ง `/aggregates` (รวมทุกอย่าง) และ `/summary`, `/events-by-day`, `/events-by-type`, `/events-by-status` แยก
**สถานะ:** Frontend ใช้เฉพาะ `/aggregates` เท่านั้น — sub-endpoints ไม่ถูกเรียกจาก UI
**แนวทาง:** Mark deprecated หรือลบ sub-endpoints เพื่อลด maintenance surface

| Priority | Effort | Impact |
|----------|--------|--------|
| P3 | 0.5d | ลด code maintenance, API surface ชัดเจนขึ้น |

---

### 1.6 `ErrorHandlerService` — Hardcoded Thai Strings

**ปัจจุบัน:** [error-handler.service.ts](file:///d:/Project/myProject/AI_VISION/frontend/src/app/core/services/error-handler.service.ts#L18-L71) มี hardcoded Thai strings เช่น `'เกิดข้อผิดพลาด'`, `'แจ้งเตือน'` — ไม่ผ่าน i18n
**แนวทาง:** ใช้ `TranslateService` แทน hardcoded strings ทั้งหมด

| Priority | Effort | Impact |
|----------|--------|--------|
| P1 | 0.5d | i18n consistency, รองรับภาษาอังกฤษ |

---

## 2. 🎨 UX/UI Enhancement

### 2.1 Pipeline List — ขาด Empty State ที่สวยงาม

**แนวทาง:** เมื่อไม่มี pipeline ให้แสดง illustration + CTA button "สร้าง Pipeline แรก" แทนตารางว่าง — ใช้ `EmptyStateComponent` ที่มีอยู่แล้วใน `shared/components/empty-state/`

| Priority | Effort | Impact |
|----------|--------|--------|
| P1 | 0.5d | First-time UX ดีขึ้นมาก |

---

### 2.2 Global Loading State — ไม่สม่ำเสมอ

**ปัจจุบัน:** แต่ละ component จัดการ `loading = signal(false)` เอง — บาง component ใช้ `MatProgressBar`, บางที่ใช้ `MatSpinner`, บางที่ใช้ `SkeletonLoader`
**แนวทาง:** สร้าง **Loading State Convention**:
- **ตาราง** → `SkeletonLoader` (มีแล้ว)
- **กราฟ** → `SkeletonLoader` (มีแล้ว)
- **Action (start/stop/delete)** → `MatProgressBar` ด้านบนตาราง
- **Page-level** → Progress bar ใน layout

| Priority | Effort | Impact |
|----------|--------|--------|
| P2 | 1d | ความ consistent ของ UX |

---

### 2.3 Playback — เพิ่ม Thumbnail Preview บน Seek Bar

**ปัจจุบัน:** [playback.component.ts](file:///d:/Project/myProject/AI_VISION/frontend/src/app/features/playback/playback.component.ts) มี heatmap gradient บน seek bar แล้ว ✅ แต่ยังไม่มี thumbnail preview เมื่อ hover
**แนวทาง:** ใช้ `<canvas>` capture frame ที่ตำแหน่ง seek แล้วแสดงเป็น tooltip popup

| Priority | Effort | Impact |
|----------|--------|--------|
| P3 | 2-3d | Premium UX สำหรับ Playback |

---

### 2.4 Analytics — เพิ่ม Chart Types

**ปัจจุบัน:** มี 5 กราฟ (Line trend, Pie type, Pie status, Radar, Heatmap)
**แนวทาง เพิ่ม:**
1. **Bar Chart** — เปรียบเทียบ event count ระหว่างกล้อง
2. **Stacked Area** — event trend แยกตาม type (layered)
3. **Top-N Table** — กล้อง/pipeline ที่มี event มากที่สุด

| Priority | Effort | Impact |
|----------|--------|--------|
| P1 | 1-2d | ข้อมูลเชิงลึกสำหรับผู้บริหาร |

---

### 2.5 Camera List — เพิ่ม View Toggle (Card / Table)

**ปัจจุบัน:** Camera list แสดงเป็น card view เท่านั้น
**แนวทาง:** เพิ่มปุ่ม toggle ระหว่าง Card view (ปัจจุบัน) และ Table view (compact) — เก็บ preference ใน `localStorage`

| Priority | Effort | Impact |
|----------|--------|--------|
| P2 | 1d | ใช้งานง่ายขึ้นเมื่อมีกล้องเยอะ |

---

### 2.6 Events — Bulk Action UX

**ปัจจุบัน:** API มี `/events/bulk-handle` แล้ว ✅ แต่ UI อาจยังไม่มี checkbox เลือกหลายรายการ
**แนวทาง:** เพิ่ม:
- Checkbox column ใน event table
- "Select all on page" toggle
- Floating action bar เมื่อเลือก > 0 items (Mark Handled / Dismiss)

| Priority | Effort | Impact |
|----------|--------|--------|
| P1 | 1d | ประหยัดเวลาจัดการ event ได้มาก |

---

### 2.7 Breadcrumb Navigation

**ปัจจุบัน:** ไม่มี breadcrumb — ผู้ใช้ใน deep pages (เช่น `/locations/:id/map`, `/users/:id/face`) ไม่ทราบ context
**แนวทาง:** สร้าง `BreadcrumbComponent` ใน layout ที่อ่าน route data

| Priority | Effort | Impact |
|----------|--------|--------|
| P3 | 1d | Navigation clarity |

---

### 2.8 Keyboard Shortcut Help Dialog

**ปัจจุบัน:** Playback มี shortcuts ครบ (Space, ←→, F, M, N, P, [, ]) แต่ผู้ใช้ไม่ทราบ
**แนวทาง:** เพิ่มปุ่ม `?` หรือ icon `keyboard` ที่เปิด shortcut cheatsheet dialog

| Priority | Effort | Impact |
|----------|--------|--------|
| P3 | 0.5d | Discoverability |

---

## 3. 🔄 Code Deduplication

### 3.1 `companyId` Parameter Pattern ซ้ำ

**ปัจจุบัน:** ทุก service method ใน frontend มี pattern ซ้ำ:
```typescript
let params = new HttpParams();
if (companyId) params = params.set('company_id', companyId);
```
**แนวทาง:** สร้าง `buildParams()` helper ใน `BaseCrudService` หรือ utility function

| Priority | Effort | Impact |
|----------|--------|--------|
| P2 | 0.5d | ลดโค้ดซ้ำ ~100 บรรทัด |

---

### 3.2 `BaseCrudService` ใช้ไม่เต็มที่

**ปัจจุบัน:** มี [base-crud.service.ts](file:///d:/Project/myProject/AI_VISION/frontend/src/app/core/services/base-crud.service.ts) แต่ service ส่วนใหญ่ไม่ได้ extend — เขียน CRUD ซ้ำเอง
**แนวทาง:** Refactor `CameraService`, `PipelineService`, `EventService` ให้ extend `BaseCrudService<T>`

| Priority | Effort | Impact |
|----------|--------|--------|
| P3 | 2d | ลดโค้ดซ้ำ, pattern สม่ำเสมอ |

---

### 3.3 Frontend `list()` vs `listPaged()` — Dual API

**ปัจจุบัน:** ทั้ง `CameraService` และ `PipelineService` มีทั้ง `list()` (backward-compat, map เอา `.items`) และ `listPaged()` (คืน response เต็ม)
**แนวทาง:** Deprecate `list()` → ย้ายผู้เรียกทั้งหมดไปใช้ `listPaged()` แล้วลบ `list()`

| Priority | Effort | Impact |
|----------|--------|--------|
| P2 | 1d | ลดความสับสน, API surface ชัดเจน |

---

### 3.4 Dashboard API — Sub-endpoints ซ้ำกับ Aggregates

(ดูรายละเอียดใน 1.5 ด้านบน)

---

## 4. ✨ Visual Polish

### 4.1 Chart Palette — ยังมี Hardcoded สีบางจุด

**ปัจจุบัน:** Analytics ใช้ `ChartThemeService` แล้ว ✅ แต่ `statusColors` ใน [analytics.component.ts:L554](file:///d:/Project/myProject/AI_VISION/frontend/src/app/features/analytics/analytics.component.ts#L554) ยัง hardcode
**แนวทาง:** ย้าย status color map ไปอยู่ใน `ChartThemeService`

| Priority | Effort | Impact |
|----------|--------|--------|
| P2 | 0.5d | Theming consistency |

---

### 4.2 Toastr Messages — i18n ไม่ครบ

**ปัจจุบัน:** Pipeline delete dialog ใช้ hardcoded Thai (`ลบ Pipeline`, `คุณแน่ใจหรือไม่`) — ไม่ผ่าน `TranslateService`
**แนวทาง:** ย้ายข้อความทั้งหมดใน confirm dialogs ไปใช้ i18n keys

| Priority | Effort | Impact |
|----------|--------|--------|
| P1 | 0.5d | Full i18n support |

---

### 4.3 Pipeline Dialog — ขนาดไฟล์ใหญ่เกินไป

**ปัจจุบัน:** `pipeline-dialog.component.html` = **45KB**, `pipeline-dialog.component.ts` = **32KB** — รวมกัน 77KB
**แนวทาง:** แยกเป็น sub-components ตามขั้นตอน:
- `PipelineStepCameraComponent`
- `PipelineStepModelComponent`
- `PipelineStepAlertsComponent`
- `PipelineStepRoiComponent`

| Priority | Effort | Impact |
|----------|--------|--------|
| P2 | 2-3d | Maintainability, reusability |

---

### 4.4 Dark Mode Toggle

**ปัจจุบัน:** มี Cyber theme (dark) เป็นค่าเริ่มต้น — ไม่มี light mode toggle
**แนวทาง:** เพิ่ม toggle ใน Settings/Header ที่สลับ CSS variables

| Priority | Effort | Impact |
|----------|--------|--------|
| P3 | 2d | User preference |

---

### 4.5 Responsive — Mobile Polish

**ปัจจุบัน:** Gap analysis ระบุว่ายังต้อง "จูน responsive เพิ่มตามอุปกรณ์จริง"
**แนวทาง:** Focus on:
- Dashboard summary cards → stack vertically on mobile
- Pipeline table → card view on small screens
- Playback → full-width video, collapsible clip list

| Priority | Effort | Impact |
|----------|--------|--------|
| P3 | 2-3d | Mobile usability |

---

## 5. 🆕 New Features (เพิ่มเติม)

### 5.1 E-Map — Drag & Drop Camera Pins

**ปัจจุบัน:** ตำแหน่งกล้องบนแผนที่ต้องกรอกผ่านฟอร์ม — ไม่สามารถลากวางได้
**แนวทาง:** ใช้ Leaflet marker `draggable: true` + save position on `dragend`

| Priority | Effort | Impact |
|----------|--------|--------|
| P2 | 2-4d | UX ระดับ Enterprise |

---

### 5.2 Model Versioning & Rollback

**ปัจจุบัน:** [ai_model_versioning.py](file:///d:/Project/myProject/AI_VISION/backend/app/services/ai_model_versioning.py) มีอยู่แล้ว (1KB) แต่ยังไม่ครบ
**แนวทาง:** เพิ่ม version history table + rollback API + UI selector

| Priority | Effort | Impact |
|----------|--------|--------|
| P2 | 3-4d | ป้องกัน production incident จากโมเดลใหม่ |

---

### 5.3 Worker Stats Dashboard

**ปัจจุบัน:** มี [worker_stats.py](file:///d:/Project/myProject/AI_VISION/backend/app/api/v1/endpoints/worker_stats.py) endpoint แล้ว — ต้องตรวจว่า UI แสดงผลครบหรือไม่
**แนวทาง:** สร้าง widget ใน Dashboard แสดง GPU/CPU usage, memory, active models

| Priority | Effort | Impact |
|----------|--------|--------|
| P2 | 1-2d | Ops visibility |

---

### 5.4 Batch Camera Import — Progress Feedback

**ปัจจุบัน:** `POST /cameras/batch` อ่าน CSV แล้ว import ทีเดียว — ไม่มี progress feedback
**แนวทาง:** ใช้ SSE หรือ WebSocket แจ้ง progress ทีละ row

| Priority | Effort | Impact |
|----------|--------|--------|
| P3 | 1-2d | UX สำหรับ bulk operations |

---

## Priority Matrix (สรุป)

```
Priority │ Effort   │ Feature                                    │ Category
─────────┼──────────┼────────────────────────────────────────────┼──────────
P1       │ 0.5d     │ _resolve() dedup (backend)                 │ Dedup
P1       │ 0.5d     │ ErrorHandlerService i18n                   │ Polish
P1       │ 0.5d     │ Toastr/Dialog i18n ครบ                     │ Polish
P1       │ 0.5d     │ Pipeline Empty State                       │ UX
P1       │ 1d       │ Events Bulk Action UI                      │ UX
P1       │ 1-2d     │ Analytics chart types เพิ่ม                │ Feature
P1       │ 1-2d     │ Recordings memory optimization             │ API
─────────┼──────────┼────────────────────────────────────────────┼──────────
P2       │ 0.5d     │ companyId param helper                     │ Dedup
P2       │ 0.5d     │ Chart palette centralize                   │ Polish
P2       │ 1d       │ Dashboard queries parallel                 │ API
P2       │ 1d       │ Batch Health API                           │ API
P2       │ 1d       │ Deprecate list() → listPaged()             │ Dedup
P2       │ 1d       │ Camera Card/Table toggle                   │ UX
P2       │ 1d       │ Loading state convention                   │ UX
P2       │ 2-3d     │ Pipeline Dialog split                      │ Polish
P2       │ 2-4d     │ E-Map drag pins                            │ Feature
P2       │ 3-4d     │ Model Versioning                           │ Feature
─────────┼──────────┼────────────────────────────────────────────┼──────────
P3       │ 0.5d     │ Dashboard sub-endpoints cleanup            │ API
P3       │ 0.5d     │ Keyboard shortcut help                     │ UX
P3       │ 1d       │ Breadcrumb nav                             │ UX
P3       │ 2d       │ BaseCrudService refactor                   │ Dedup
P3       │ 2d       │ Dark/Light mode toggle                     │ Polish
P3       │ 2-3d     │ Mobile responsive                          │ Polish
P3       │ 2-3d     │ Playback thumbnail preview                 │ UX
```

---

## Quick Wins แนะนำ (เริ่มเลยได้ทันที)

> [!TIP]
> **สัปดาห์ที่ 1** — P1 items ที่ใช้เวลาน้อย (รวม ~3 วัน):
> 1. `_resolve()` dedup + `companyId` param helper
> 2. i18n ครบ (ErrorHandler + Toastr + Dialogs)
> 3. Pipeline Empty State
> 4. Events Bulk Action UI (API มีแล้ว)

> **สัปดาห์ที่ 2** — P1 items ที่ใช้เวลามากขึ้น:
> 1. Recordings memory optimization
> 2. Analytics chart types เพิ่ม (Bar + Stacked Area + Top-N)

## Open Questions

> [!IMPORTANT]
> 1. **Dashboard sub-endpoints** (`/summary`, `/events-by-day` แยก) — มี external consumer อื่นนอกจาก frontend หรือไม่? ถ้าไม่มีสามารถ deprecate ได้
> 2. **Mobile priority** — ระบบนี้ใช้งานบน mobile device บ่อยแค่ไหน? ถ้าไม่บ่อยอาจลด priority ลงได้
> 3. **Dark/Light mode** — ต้องการ light mode จริงหรือไม่? หรือ Cyber dark theme เพียงพอ?
> 4. ต้องการให้เริ่ม implement หัวข้อไหนก่อนครับ?
