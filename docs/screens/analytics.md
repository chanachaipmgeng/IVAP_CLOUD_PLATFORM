# Analytics — `analytics`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`analytics`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/analytics.png`  
**Priority:** **P2** (PPE starter — วิเคราะห์เชิงลึกหลังมี event)

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `analytics` |
| **Route** | `/app/analytics` |
| **Role** | `tenant` |
| **Auth** | `authGuard` + `tenantGuard` |
| **Layout shell** | `tenant-layout` (Overview) |
| **Component หลัก** | `frontend/apps/frontend/src/app/features/analytics/analytics.component.ts` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

วิเคราะห์เหตุการณ์เชิงลึก — แนวโน้ม, heatmap วัน×ชั่วโมง, spatial/dwell, export รายงาน

**PPE:** ดูสัดส่วน event type (เช่น `head` / PPE violation), peak hour, top camera/pipeline หลัง rollout

**ต่างจาก [dashboard](./dashboard.md):** กรอง camera/pipeline + ช่วงยาว + spatial analytics + export

---

## 3. โครงสร้าง UI

```
page-header: title, Export Excel / PDF / PNG charts
filter panel (ivap-panel):
  app-date-range-filter (profile ANALYTICS — 7/30/90/custom/…)
  camera mat-select, pipeline mat-select
├── skeleton / empty-state retry
└── content
    app-kpi-grid (4 cards: total, pending, cameras, pipelines)
    charts (ngx-echarts + ChartThemeService):
      trend line, DOW×hour heatmap, type pie, status pie
      type bar ranking, stacked area by type
      hourly peak, top cameras bar, top pipelines table
      type radar, spatial heatmap, dwell time bar
```

| Chart | ข้อมูล |
|-------|--------|
| DOW×hour | `events_by_dow_hour` + timezone subtitle |
| Stacked area | `events_by_day_and_type` (fallback ratio) |
| Spatial | `GET /dashboard/spatial-heatmap` — bbox centroids |
| Dwell | `GET /dashboard/dwell-time` — session clustering |

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Date range | preset / custom | debounce 400ms → reload |
| Camera / pipeline | mat-select | filter aggregates |
| Export Excel | ปุ่ม | multi-sheet workbook (Meta, Summary, ByDay, …) |
| Export PDF | ปุ่ม | KPI + chart PNG snapshots |
| Export PNG | ปุ่ม | download trend/type/status/radar/heatmap |
| Retry | empty-state | `loadAnalyticsData()` |

---

## 5. User flows

### Happy path

1. Sidebar Analytics → default 30 วัน
2. เลือก camera PPE site → KPI + charts อัปเดต
3. ดู DOW×hour heatmap — ช่วง peak
4. Export PDF ส่งรายงาน supervisor

### Edge cases

| กรณี | พฤติกรรม |
|------|----------|
| Custom range ไม่ครบ start/end | ไม่ fetch |
| ไม่มี spatial bbox | empty state + hint `detections[].bbox` |
| ไม่มี dwell sessions | empty state |
| API fail | `loadError` + toast `ANALYTICS_PAGE.LOAD_ERR` |
| เปลี่ยนภาษา | rebuild charts ไม่ refetch |

---

## 6. ฟอร์ม / Validation

Reactive `filterForm` — ไม่มี submit; custom date ต้องมี start+end

---

## 7. API / Services

| การกระทำ | Endpoint | Service |
|----------|----------|---------|
| Aggregates | GET `/api/v1/dashboard/aggregates` | `DashboardService.getAggregates` |
| Spatial | GET `/dashboard/spatial-heatmap` | `getSpatialHeatmap` |
| Dwell | GET `/dashboard/dwell-time` | `getDwellTime` |
| Filter lists | GET `/cameras`, `/pipelines` | `CameraService`, `PipelineService` |
| Export | client-side | `ExportService` |

Query params: `start_date`, `end_date`, `pipeline_id`, `camera_id`, `heatmap_timezone` (IANA browser)

---

## 8. Guards / Redirects

Tenant guards — ไม่มี redirect พิเศษ

---

## 9. Feature flags

ไม่ซ่อนหน้า — spatial/dwell ว่างถ้า worker ไม่ส่ง bbox / session data

---

## 10. i18n

Prefix `ANALYTICS.*`, `ANALYTICS_PAGE.*`, `ANALYTICS_EXPORT.*`, `COMMON.DATE_*`  
Chart type/status ผ่าน `translateEventType` / `translateEventStatus`

**Backlog:** หัวข้อ chart หลายอันใน template ยัง EN hardcoded (Events Trend, Top Cameras, …)

---

## 11. Responsive

Filter stack mobile; KPI 1→2→4 cols; charts full-width stack; export buttons wrap ใน `page-header-actions`

---

## 12. Screenshots

`analytics.png` — 1440×900, แนะนำมี KPI + trend + heatmap

---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Filter camera/pipeline | ☑ | |
| Date presets | ☑ | ANALYTICS_DATE_RANGE_PROFILE |
| Export PDF/Excel | ☐ | smoke |
| Spatial empty ไม่ crash | ☑ | |
| Light theme charts | ☐ | |

---

## 14. Known gaps / backlog

- Chart section titles บางส่วนยังภาษาอังกฤษใน HTML
- Top pipelines table headers (Camera, Events, %) ยัง EN
- Spatial/dwell ต้อง payload worker ครบ — ไม่ใช่ PPE default
