# แดชบอร์ด — `dashboard`

**อัปเดต:** 2026-06-17  
**Product Hub:** [`dashboard`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/dashboard.png`  
**Priority:** **P1** (แนะนำใน PPE journey — audit §I.1 ข้อ 8)

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `dashboard` |
| **Route** | `/app/dashboard` |
| **Role** | `tenant` |
| **Auth** | `authGuard` + `tenantGuard` |
| **Layout shell** | `tenant-layout` (sidebar กลุ่ม Overview — รายการแรก) |
| **Component หลัก** | `frontend/apps/frontend/src/app/features/dashboard/dashboard.component.ts` |
| **Default redirect** | `/app` → `/app/dashboard` |
| **M3 host** | `ivap-m3-native block` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

ศูนย์บัญชาการ (Command Center) — สรุปสถานการณ์ tenant ในหน้าเดียว: KPI, กราฟแนวโน้ม, ป้ายการตรวจจับ, recent detections, รูปแบบกิจกรรม (insights)

**PPE:** หลังตั้ง pipeline แล้ว ดูเหตุการณ์วันนี้ / pending, กรองตามกล้องหรือ pipeline, เปิด snapshot จากรายการล่าสุดได้เร็ว

**ผู้ใช้:** Company Admin, supervisor, operator

---

## 3. โครงสร้าง UI

```
page-header
├── page-header-title (TITLE, SUBTITLE)
└── page-header-actions
    ├── LIVE badge (เมื่อ WS รับ event)
    ├── ivap-filter-toolbar
    │   ├── last update chip
    │   ├── ช่วงวัน 7/14/30 + RANGE_PERIOD (start – end ถึงวันนี้)
    │   ├── กรองกล้อง (lg+)
    │   ├── กรอง pipeline (xl+)
    │   └── ล้างตัวกรอง
    └── ivap-page-toolbar
        ├── detection alerts (mat-icon-button)
        ├── refresh (mat-icon-button)
        └── badge ข้อมูลพร้อม / โหลดล้มเหลว

app-setup-checklist
live-new banner (pendingNewCount จาก WS — รีเฟรชกราฟ)
load-fail banner (retry)
├── skeleton (initial load)
└── content
    app-kpi-grid (5 cards): cameras, pipelines (+ LIVE), events, face 24h, users
    pending shortcut → /app/events?status=pending
    camera status strip (เมื่อมีกล้อง)
    empty CTA (ไม่มีกล้อง)
    dashboard-body (xl: 12-col grid)
    │  ซ้าย (7 col)
    │  ├── กิจกรรมเหตุการณ์ — stacked bar (events_by_day_and_type)
    │  └── คู่กัน: ป้ายการตรวจจับ | ประเภทการตรวจจับ (donut)
    │  ขวา (5 col)
    │  └── เหตุการณ์ล่าสุด — scroll list (12 รายการ, สูง sync คอลัมน์ซ้ายบน xl)
    dashboard-insights (เต็มความกว้าง)
    ├── hourly peak + top cameras (2 col)
    ├── DOW×hour heatmap
    └── top pipelines table
    ลิงก์ → /app/analytics
```

| องค์ประกอบ | Component / รายละเอียด |
|------------|------------------------|
| KPI | `app-statistics-card` + `app-kpi-grid` — ลิงก์ไป cameras/pipelines/events/users |
| Recent events | รายการแนวตั้ง thumbnail + confidence + status badge → `EventDetailDialogComponent` |
| Detection labels | `detections_by_label` จาก aggregates; ว่าง → `app-empty-state` compact |
| Charts | `ngx-echarts` + `ChartThemeService`; `@defer (on viewport)` |
| Welcome | `WelcomeWizardComponent` ครั้งแรก (`ivap_welcome_seen`) |
| Realtime | WS `/events` — prepend alarm wall, `pendingNewCount`, LIVE badges |

**เลย์เอาต์ (มิ.ย. 2569):** ไม่มีกราฟ status pie; alarm wall อยู่คอลัมน์ขวา; labels + types คู่กันด้านล่าง trend bar

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| ช่วงวัน | mat-select 7/14/30 (i18n) | reload aggregates + charts; แสดง `RANGE_PERIOD` |
| กรองกล้อง / pipeline | mat-select toolbar | query `camera_id` / `pipeline_id` บน aggregates |
| ล้างตัวกรอง | ปุ่ม stroked | reset filters + reload |
| Refresh | mat-icon-button | `loadData(false)` |
| Detection alerts | mat-icon-button bell | mute/unmute `DetectionAlertService` + localStorage |
| Live banner | ปุ่มรีเฟรช | merge WS events เข้ากราฟ |
| KPI card | คลิก | navigate ตาม `link` |
| Pending shortcut | ลิงก์ | `/app/events?status=pending` |
| Event tile | คลิก / Enter / Space | event detail dialog; hover preview ภาพ |
| View analytics | ปุ่มใน insights | `/app/analytics` |
| Retry banner | หลัง load fail | refresh |

---

## 5. User flows

### Happy path (PPE)

1. Login → redirect dashboard (default home)
2. ดู KPI: running pipelines, events today, pending
3. เลือกช่วง 7 วัน — ดู stacked bar + donut ประเภท
4. กรอง pipeline PPE — กราฟและ KPI สะท้อน scope
5. รายการล่าสุด — คลิกการ์ด PPE → snapshot ใน dialog
6. เลื่อนลง insights — heatmap ช่วง peak; เปิด Analytics เต็มรูปแบบ

### Edge cases

| กรณี | พฤติกรรม |
|------|----------|
| ไม่มีกล้อง | empty state `EMPTY_ALARMS_*` / CTA เพิ่มกล้อง (i18n) |
| ไม่มี detection labels | `app-empty-state` compact ในการ์ดป้ายการตรวจจับ |
| API fail | `loadOk=false`, banner + toast |
| WS event ใหม่ | `pendingNewCount` + banner; alarm wall prepend ทันที |
| WS disconnect | ไม่มี LIVE badge; กราฟไม่อัปเดตจนกว่ารีเฟรช |
| เปลี่ยนภาษา | rebuild chart labels ไม่ refetch |
| Welcome wizard | แสดงครั้งแรก; audit ตั้ง `ivap_welcome_seen` ก่อน automation |

---

## 6. ฟอร์ม / Validation

ไม่มีฟอร์ม submit — toolbar ใช้ `mat-select` (ngModel) + `ivapField="toolbar"`

---

## 7. API / Services

| การกระทำ | Endpoint / ช่องทาง | Service |
|----------|-------------------|---------|
| Aggregates | GET `/api/v1/dashboard/aggregates?days=&type_days=&camera_id=&pipeline_id=&heatmap_timezone=` | `DashboardService.getAggregates` |
| Cameras | GET `/cameras` | `CameraService.list` |
| Latest events | GET `/events?limit=12` | `EventService.list` |
| User count | GET `/users?limit=1` | `UserService.list` → `total` |
| Face 24h | GET face events list | `EventService.listFaces` |
| WS | `/events?token=` | prepend alarm wall + pipeline lifecycle |

**Aggregates สำคัญ:** `summary`, `events_by_day`, `events_by_day_and_type`, `events_by_type`, `events_by_dow_hour`, `events_heatmap_timezone`, `hourly_distribution`, `top_cameras`, `top_pipelines`, **`detections_by_label`** (จาก `payload.detections[]`, limit 20)

---

## 8. Guards / Redirects

Tenant guards; เป็นหน้า home หลัง login (non-superadmin)

---

## 9. Feature flags

ไม่ซ่อน dashboard — Face KPI แสดงเสมอ (อาจ 0 สำหรับ PPE-only tenant)

---

## 10. i18n

Prefix `DASHBOARD.*` — `TITLE`, `RANGE_DAYS`, `RANGE_PERIOD`, `RANGE_14D`, `FILTER_*`, `ALARM_WALL_*`, `CHART_*`, `CHART_LABELS_EMPTY_*`, `INSIGHTS_*`, `LIVE_*`  
ช่วงวันใช้ `COMMON.DATE_7D` / `COMMON.DATE_30D`  
Chart labels ผ่าน `translateEventType`, `translateDetectionLabel`

---

## 11. Responsive

- KPI grid: 1 → 2 → 3 → 5 cols
- Header: `ivap-filter-toolbar` + `ivap-page-toolbar` wrap; ตัวกรองกล้อง/pipeline ซ่อนบนมือถือ (มีแบนเนอร์ `FILTER_ACTIVE` บน lg↓)
- Main grid: 1 col → xl 7+5; events panel สูงเท่าคอลัมน์กราฟ (ResizeObserver)
- Insights: 1 → 2 col สำหรับ hourly + top cameras

---

## 12. UI chrome (มาตรฐาน)

| รายการ | สถานะ |
|--------|--------|
| `ivap-m3-native` host | ☑ |
| `page-header` / `page-header-actions` | ☑ |
| `ivap-filter-toolbar` + `ivapField="toolbar"` | ☑ |
| `ivap-page-toolbar` + `mat-icon-button` refresh | ☑ |
| `ivap-panel` การ์ดกราฟ | ☑ |
| Cancel / secondary | `mat-stroked-button` ใน empty states |
| `app-empty-state` | ☑ ป้ายการตรวจจับว่าง (`compact`) |

อ้างอิง: [`frontend-ui-chrome.md`](../frontend-ui-chrome.md)

---

## 13. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `dashboard.png` | ~1184×814 (#main-content) | แนะนำมี KPI + main grid + อย่างน้อย 1 chart |

```powershell
.\scripts\capture-product-hub-screenshots.ps1 -Light
```

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 14. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| โหลด &lt;10s | ☑ | seed + Redis cache aggregates |
| กราฟไม่ error ว่าง | ☑ | หลังมี event |
| Pending badge navbar sync | ☑ | ผ่าน WS/events |
| Toolbar M3 alignment | ☑ | filter + page toolbar มิ.ย. 2569 |
| ช่วงวัน i18n + RANGE_PERIOD | ☑ | |
| Detection labels empty-state | ☑ | ไม่แสดง payload technical text |
| WS live banner + refresh | ☑ | |
| Light theme charts | ☐ | smoke |

---

## 15. Known gaps / backlog

- Analytics ลึกกว่า (spatial, dwell, export) → [analytics](./analytics.md)
- Snapshot Product Hub ควรรีแคปหลังเปลี่ยนเลย์เอาต์หลัก
