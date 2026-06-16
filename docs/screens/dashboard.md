# แดชบอร์ด — `dashboard`

**อัปเดต:** 2026-06-16  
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

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

ศูนย์บัญชาการ (Command Center) — สรุปสถานการณ์ tenant ในหน้าเดียว: KPI, กราฟเหตุการณ์, alarm wall, face events 24h

**PPE:** หลังตั้ง pipeline แล้ว ใช้ดูภาพรวมเหตุการณ์วันนี้ / pending และเปิด snapshot จาก alarm wall ได้เร็ว

**ผู้ใช้:** Company Admin, supervisor, operator

---

## 3. โครงสร้าง UI

```
page-header: title, last update, range days (7/14/30), refresh, detection alerts toggle, badges
app-setup-checklist
load-fail banner (retry)
├── skeleton (initial load)
└── content
    app-kpi-grid (5 cards)
    │  cameras, pipelines (+ LIVE badge WS), events, face 24h, users
    empty CTA (no cameras)
    grid 2 col:
    │  alarm picture wall (12 latest events)
    │  camera status list
    charts row: events by day (bar), events by type (pie), status (pie)
```

| องค์ประกอบ | Component / รายละเอียด |
|------------|------------------------|
| KPI | `app-statistics-card` + `app-kpi-grid` — ลิงก์ไป cameras/pipelines/events/users |
| Alarm wall | grid 2×N thumbnail → คลิก `EventDetailDialogComponent` |
| Charts | `ngx-echarts` + `ChartThemeService` (sync ธีม dark/light) |
| Welcome | `WelcomeWizardComponent` ครั้งแรก (`ivap_welcome_seen`) |
| Realtime | WS `/events` — อัปเดต pipeline count + detection counters |

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| ช่วงวัน | mat-select 7/14/30 | reload aggregates + charts |
| Refresh | ปุ่ม | `loadData(false)` |
| Detection alerts | toggle bell | mute/unmute `DetectionAlertService` + localStorage |
| KPI card | คลิก | navigate ตาม `link` |
| Alarm tile | คลิก / Enter / Space | event detail dialog |
| Retry banner | หลัง load fail | refresh |

---

## 5. User flows

### Happy path (PPE)

1. Login → redirect dashboard (default home)
2. ดู KPI: running pipelines, events today, pending
3. ช่วง 7 วัน — กราฟ bar/pie มีข้อมูลหลังมี event
4. Alarm wall — คลิกการ์ด PPE → ดู snapshot ใน dialog
5. Toggle detection alerts เปิด — ได้ toast เมื่อมี event ใหม่ (ไม่ซ้ำ navbar design)

### Edge cases

| กรณี | พฤติกรรม |
|------|----------|
| ไม่มีกล้อง | empty state «Add Your First Camera» (EN hardcoded ใน template — backlog i18n) |
| API fail | `loadOk=false`, banner + toast |
| WS disconnect | KPI pipeline badge ไม่แสดง LIVE |
| เปลี่ยนภาษา | rebuild chart labels ไม่ refetch |
| Welcome wizard | แสดงครั้งแรก; audit ตั้ง `ivap_welcome_seen` ก่อน automation |

---

## 6. ฟอร์ม / Validation

ไม่มีฟอร์ม submit — มี `mat-select` ช่วงวัน (ngModel)

---

## 7. API / Services

| การกระทำ | Endpoint / ช่องทาง | Service |
|----------|-------------------|---------|
| Aggregates | GET `/api/v1/dashboard/aggregates?days=` | `DashboardService.getAggregates` |
| Cameras | GET `/cameras` | `CameraService.list` |
| Latest alarms | GET `/events?limit=12` | `EventService.list` |
| User count | GET `/users?limit=1` | `UserService.list` → `total` |
| Face 24h | GET face events list | `EventService.listFaces` |
| WS | `/events?token=` | pipeline lifecycle + detections |

Summary fields: `active_cameras`, `running_pipelines`, `total_events`, `pending_events`

---

## 8. Guards / Redirects

Tenant guards; เป็นหน้า home หลัง login (non-superadmin)

---

## 9. Feature flags

ไม่ซ่อน dashboard — Face KPI แสดงเสมอ (อาจ 0 สำหรับ PPE-only tenant)

---

## 10. i18n

Prefix `DASHBOARD.*` — `TITLE`, `RANGE_DAYS`, `ALARM_WALL_*`, `CHART_*`, `TOAST_LOAD_ERR`  
Chart labels ผ่าน `translateEventType` / `translateEventStatus`

---

## 11. Responsive

KPI grid: 1 → 2 → 3 → 5 cols; alarm grid 2 col; header actions stack mobile (`page-header-actions`); chart stack 1 col บนมือถือ

---

## 12. Screenshots

`dashboard.png` — 1440×900, แนะนำมี KPI + อย่างน้อย 1 chart

---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| โหลด &lt;10s | ☑ | seed |
| กราฟไม่ error ว่าง | ☑ | หลังมี event |
| Pending badge navbar sync | ☑ | ผ่าน WS/events |
| `mat-label` ช่วงวัน | ☑ | ui-audit r2 |
| Welcome wizard step dots 32px | ☑ | ui-audit r2 |
| Detection alerts toggle | ☑ | localStorage |
| Light theme charts | ☐ | smoke |

---

## 14. Known gaps / backlog

- Empty state «Welcome to IVAP» / «Add Your First Camera» ยังเป็นภาษาอังกฤษ hardcoded
- Range options label «Last 7 Days» ใน template ยัง EN — ควร i18n
- Analytics ลึกกว่า → [analytics](../product-hub/ivap-product-overview.html) (P2)
