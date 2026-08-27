# Analytics — `analytics`

**อัปเดต:** 2026-06-17  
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

**PPE:** ดูสัดส่วน event type (เช่น `head` / PPE violation), peak hour, top pipeline หลัง rollout

**ต่างจาก [dashboard](./dashboard.md):** กรอง camera/pipeline + ช่วงยาวกว่า + stacked area + status/radar/bar ranking + ตาราง pipeline % + spatial analytics + export

**ใช้ร่วมกับ Dashboard:** `app-ivap-chart-panel`, `ivap-charts.scss`, `dashboard-chart-builders.ts` (heatmap, hourly, top pipelines, stacked area, event type donut)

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

§ Detection overview (layout คล้าย Dashboard)
  app-ivap-chart-panel: stacked area รายวันแยกประเภท
  ivap-charts-pair: event type donut | event status donut

§ Activity patterns (shared insights กับ Dashboard)
  ivap-charts-pair: hourly peak | top pipelines bar (+ CTA pipelines)
  app-ivap-chart-panel: DOW×hour heatmap

§ Detailed breakdown (เฉพาะ Analytics)
  ivap-charts-pair: type bar ranking | type radar
  app-ivap-chart-panel: pipeline ranking table (% ของ total)

§ Spatial analytics (เฉพาะ Analytics)
  ivap-charts-pair: spatial heatmap | dwell time bar
```

| Chart | ข้อมูล | Builder ร่วม |
|-------|--------|--------------|
| Stacked area | `events_by_day` + `events_by_day_and_type` | `buildStackedAreaChartOptions` |
| Type donut | `events_by_type` | `buildEventTypeDonutOptions` |
| Hourly / heatmap / top pipelines | aggregates | `dashboard-chart-builders` |
| Spatial | `GET /dashboard/spatial-heatmap` | component-local |
| Dwell | `GET /dashboard/dwell-time` | component-local |

**ลบแล้ว (ซ้ำ Dashboard / ลด noise):** line trend รายวัน, top cameras bar

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Date range | preset / custom | debounce 400ms → reload |
| Camera / pipeline | mat-select | filter aggregates |
| Export Excel | ปุ่ม | multi-sheet workbook (Meta, Summary, ByDay, …) |
| Export PDF | ปุ่ม | KPI + chart PNG snapshots |
| Export PNG | ปุ่ม | download stacked area / type / status / radar / heatmap / … |
| Retry | empty-state | `loadAnalyticsData()` |
| Manage pipelines | CTA ในแผน top pipelines | `/app/pipelines` |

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
| ไม่มี spatial bbox | `app-empty-state` + i18n `ANALYTICS.SPATIAL_EMPTY_*` |
| ไม่มี dwell sessions | `app-empty-state` + i18n `ANALYTICS.DWELL_EMPTY_*` |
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

Prefix `ANALYTICS.*`, `ANALYTICS_PAGE.*`, `ANALYTICS_EXPORT.*`, `DASHBOARD.CHART_*` (แผนที่แชร์กับ Dashboard), `COMMON.DATE_*`  
Chart type/status ผ่าน `translateEventType` / `translateEventStatus`

---

## 11. Responsive

Filter stack mobile; KPI 1→2→4 cols; `ivap-charts-pair` 1→2 cols; export buttons wrap ใน `page-header-actions`

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `analytics.png` | ~1184×814 (#main-content) | แนะนำมี KPI + stacked area + insights section |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Filter camera/pipeline | ☑ | |
| Date presets | ☑ | ANALYTICS_DATE_RANGE_PROFILE |
| Layout สอดคล้อง Dashboard | ☑ | ivap-chart-panel + shared builders |
| Export PDF/Excel | ☐ | smoke |
| Spatial empty ไม่ crash | ☑ | |
| Light theme charts | ☐ | |

---

## 14. Known gaps / backlog

- Spatial/dwell ต้อง payload worker ครบ — ไม่ใช่ PPE default
- ยังไม่มี detection labels chart (อยู่ Dashboard command center เท่านั้น)
