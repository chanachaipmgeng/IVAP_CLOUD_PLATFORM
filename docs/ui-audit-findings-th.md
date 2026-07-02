# ผลตรวจ UI บนเว็บจริง (IVAP)

**วันที่ตรวจ:** 16 มิ.ย. 2569 (รอบ 1–3) · **2 ก.ค. 2569 (รอบ 4 — ล่าสุด, ดู § ผลตรวจรอบ 4)**  
**สภาพแวดล้อม:** `http://localhost:4200` + API `:8000` · viewport **1440×900** · ธีม dark · login `admin@acmemfg.com`  
**วิธีตรวจ:** Playwright เปิดทุก route + แคปภาพ + heuristic (overflow, label, ปุ่ม disabled, click target) + ตรวจภาพด้วยตา  
**ไฟล์แนบ:** [ui-audit-report.md](./ui-audit-report.md) · [ui-audit-report.json](./ui-audit-report.json) · ภาพใน [ui-audit-screenshots/](./ui-audit-screenshots/)

รันซ้ำ:

```powershell
cd scripts/product-hub-screenshots
node ui-audit.mjs
```

---

## ดำเนินการแล้ว (รอบ 1 — 16 มิ.ย. 2569)

| ลำดับ | รายการ | ไฟล์หลัก |
|------|--------|----------|
| 1 | Toast `[object Object]` → `formatApiError()` | `core/utils/format-api-error.ts`, `integration-routing-panel.component.ts` |
| 2 | Tooltip «เพิ่มเติม» ค้างเมื่อเปิดเมนู | `tenant-layout.component.html` |
| 3 | Pipelines: ปุ่มเทมเพลตเป็นภาษาไทย + chip กล้องคลิกใหญ่ขึ้น | `pipeline-list.component.html`, `th.json` / `en.json` |
| 4 | Cameras: chip ไปป์ไลน์ min-height + toolbar wrap | `camera-list.component.html` |
| 5 | Events: แยกแถบ saved views ด้วย border/spacing | `event-list.component.html` |
| 6 | Setup checklist: ไทย, ซ่อนได้, ลิงก์ `/app/locations` ถูกต้อง | `setup-checklist/*` |
| 7 | Settings แจ้งเตือน: hint SMTP ปิด + แบนเนอร์ไทย | `settings-notifications.component.html`, i18n |
| 8 | Live stream: ป้าย «รอสัญญาณ» เป็น `status-warning` + padding ล่าง | `live-stream.component.html` |
| — | Settings nav: `gap-1` ระหว่างรายการ | `settings-nav.component.html` |

**ยังไม่ทำในรอบนี้:** แยกคอลัมน์ config vs ping กล้อง, ฟอร์ม integration แบบ modal, dashboard welcome wizard ภาษาไทย

---

## ดำเนินการแล้ว (รอบ 2 — 16 มิ.ย. 2569)

| ลำดับ | รายการ | ไฟล์หลัก |
|------|--------|----------|
| 1 | Pipelines/Cameras: chip กล้อง/ไปป์ไลน์ `mat-stroked-button` สูง ≥32px | `pipeline-list.component.html`, `camera-list.component.html` |
| 2 | Audit กด «สร้างไปป์ไลน์ใหม่» ผ่าน `data-testid="pipeline-add-btn"` | `pipeline-list.component.html`, `ui-audit.mjs` |
| 3 | **ai-studio-datasets** false positive: regex `/500/` จับเลข `15500` ใน image count | `ui-audit.mjs` (ใช้ `\b500\b`) |
| 4 | Dashboard: `mat-label` ช่วงวัน + toolbar M3 + เลย์เอาต์/insights | `dashboard.component.*` |
| 5 | Welcome wizard: จุด step ขยาย hit area 32×32px | `welcome-wizard.component.ts` |
| 6 | Toast ปุ่ม Close ขยายเป็น 32×32px | `styles.scss` |
| 7 | Datasets: empty state โหลดไม่สำเร็จ + ปุ่มลองใหม่ | `dataset-list.component.*` |
| 8 | Audit: ข้าม toast/paginator, ตั้ง `ivap_welcome_seen` ก่อนรัน | `ui-audit.mjs` |

**ผล audit รอบ 2:** **0/34 หน้ามี warn/error** (เหลือเฉพาะ `info` เช่น ปุ่ม disabled ตาม design)

---

## ดำเนินการแล้ว (รอบ 3 — Mobile 390×844)

| ลำดับ | รายการ | ไฟล์หลัก |
|------|--------|----------|
| 1 | ชั้น CSS มือถือรวมศูนย์ (toolbar แนวตั้ง, ตาราง scroll, toggle สูง 36px) | `shared/styles/mobile-layout.scss` |
| 2 | App shell: ซ่อนปุ่มธีมบน xs, ภาษาแบบไอคอน | `tenant-layout`, `superadmin-layout`, `language-switcher` |
| 3 | Filter AI Studio + constants ฟิลด์ `w-full` บนมือถือ | `dataset-list`, `training-list`, `ivap-form-field.constants.ts` |
| 4 | Integration table `overflow-x-auto` | `integration-routing-panel.component.ts` |
| 5 | Audit มือถือ: `npm run audit:mobile` (390×844) | `package.json`, `ui-audit.mjs` |

**ผล audit มือถือ:** **0/34 warn/error** · Desktop 1440×900 ยัง **0/34**

---

## ผลตรวจรอบ 4 (2 ก.ค. 2569) — มาตรฐานเดียวกัน · ลดความซ้ำซ้อน · ความสวยงาม

**วิธีตรวจ:** `node ui-audit.mjs` (desktop 1440×900, dark, TH) + ตรวจภาพทั้ง 34 หน้าด้วยตา + static scan การใช้ shared components ในโค้ด
**ผล heuristic:** **2/34 หน้ามี warn** (จาก 0/34 ในรอบ 3 — regression ใหม่ทั้งคู่) · ภาพทั้งหมดใน [ui-audit-screenshots/](./ui-audit-screenshots/) · รายงานดิบ [ui-audit-report.md](./ui-audit-report.md)

### 4.1 บั๊ก/regression ที่ต้องแก้ (พบจาก heuristic + ยืนยันด้วยภาพ)

| ลำดับ | หน้า | อาการ | ไฟล์หลัก |
|------|------|-------|----------|
| 1 | `/app/cameras/list` | **ช่องค้นหากว้าง 0px** — เห็นแค่ไอคอนแว่นขยาย ริม toolbar ซ้าย พิมพ์ค้นหาไม่ได้ (`toolbar-cramped: narrow field 0px`) | `camera-list.component.html` |
| 2 | `/app/cameras/list` | select ตัวกรอง 3 ช่องแสดงแค่ค่า «ทั้งหมด» **ไม่มี `mat-label`** — ผู้ใช้ไม่รู้ว่ากรองอะไร (เทียบหน้า Events ที่มี label «Pipeline / สถานะ» ครบ) | `camera-list.component.html` |
| 3 | `/app/settings/notifications` | select «เสียงต่อชนิดเหตุการณ์» 7 ช่อง (sound registry) **ไม่มี `mat-label`** — จาก selector ใน report ยืนยันว่าเป็น `mat-select` ทั้งหมด (ฟิลด์ text Telegram/Discord มี label ครบอยู่แล้ว — ที่เห็นในภาพคือ label ในสถานะฟิลด์ว่าง) | `settings-notifications.component.html` |
| 4 | ~~`/app/company` placeholder-only~~ | **ตรวจโค้ดแล้วไม่ใช่ปัญหา** — ทุกฟิลด์มี `mat-label` ครบ (ภาพหลอกจาก label ในสถานะว่าง) | — |

**มาตรฐานที่เสนอ (กันเกิดซ้ำ):** ทุก `mat-form-field` ต้องมี `<mat-label>` เสมอ (placeholder ใช้เสริมตัวอย่างค่าได้ แต่ห้ามแทน label) — เพิ่มเป็นข้อบังคับใน `frontend-ui-chrome.md` § Form fields และถ้าเป็นไปได้เพิ่ม ESLint template rule / heuristic นี้อยู่ใน `ui-audit.mjs` แล้ว (`field-no-label`)

### 4.2 ความไม่เป็นมาตรฐานเดียวกัน (consistency)

| ลำดับ | ประเด็น | หลักฐาน | ข้อเสนอ |
|------|---------|---------|---------|
| 1 | **KPI cards ฝั่ง superadmin ไม่ใช้ `app-statistics-card`** — การ์ดเปล่าไม่มี icon tile/แถบสีใต้การ์ด ต่างจาก tenant ทุกหน้า | ภาพ `superadmin-companies.png` เทียบ `events.png` · static scan: superadmin ทุกหน้า `kpi:0` | ใช้ `app-kpi-grid` + `app-statistics-card` ชุดเดียวกัน |
| 2 | **`ivap-filter-toolbar` ไม่ครบทุกหน้า list** — users ใช้ search box ลอยใน header, locations/company-management/global-models ไม่มีเลย | adoption matrix: filter-toolbar 11 หน้า จาก list ~16 หน้า | หน้า list ที่มี search/filter ≥1 ช่องให้ย้ายเข้า `ivap-filter-toolbar` เสมอ (ตำแหน่ง/สไตล์เดียวกัน) |
| 3 | **ภาษาปนหน้า Algorithms** — «Featured Algorithms», badge «119 Algorithms Available» เป็น EN บน UI ไทย | ภาพ `algorithms.png` | เพิ่ม i18n key `ALGORITHMS.FEATURED`, `ALGORITHMS.AVAILABLE_COUNT` (มี interpolation `{{n}}`) |
| 4 | หัวข้อหน้า «ดูสดและ Playback» ปนไทย-อังกฤษ ขณะหน้าอื่นเป็นไทยล้วน («บันทึกเหตุการณ์», «วิเคราะห์ขั้นสูง») | ภาพ `live-overview.png` | ตกลง convention: ชื่อฟีเจอร์ที่เป็น brand term (Playback, AI Studio) คงอังกฤษได้ แต่ให้ระบุรายการคำอนุญาตใน `frontend-ui-chrome.md` |
| 5 | ปุ่ม view-toggle ตำแหน่งไม่ตรงกัน — pipelines อยู่แถว header actions, cameras อยู่ใน filter row, events อยู่มุมขวาของ filter panel | ภาพ 3 หน้า | มาตรฐาน: view toggle อยู่ **ขวาสุดของ filter toolbar** เสมอ (แบบ events) |

### 4.3 ความซ้ำซ้อน (โค้ด + ข้อมูลบนจอ)

| ลำดับ | ประเด็น | ข้อเสนอ |
|------|---------|---------|
| 1 | `/superadmin/models` — แถวชื่อซ้ำกันมาก (IVAP TH PPE Core v1 ×4, InsightFace ×2, YOLOv8 Person ×2) **โดยไม่มีคอลัมน์บริษัท** ผู้ดูแลแยกไม่ออกว่าแถวไหนของ tenant ใด และไม่มี search/กรอง | เพิ่มคอลัมน์ «บริษัท» + filter ตามบริษัท/ประเภท + search; พิจารณา group-by บริษัท |
| 2 | `/app/algorithms` — แถบ «Featured» ซ้ำกับการ์ด 4 ใบแรกใน grid ด้านล่างแบบเห็นพร้อมกันในจอเดียว | ให้ Featured คัดจากหมวดยอดใช้จริง หรือซ่อน Featured เมื่อผลกรอง < 12 รายการ |
| 3 | Component ยักษ์ (แนวโน้มโค้ดซ้ำภายใน): `pipeline-dialog` **1,813** บรรทัด · `pipeline-list` **1,429** · `integration-routing-panel` **1,109** · `event-list` **1,026** · `playback` 860 | แตกเป็น sub-components ตาม pattern settings (`settings-page.service`) — เริ่มจาก pipeline-dialog (แยก step ละ component) |
| 4 | แถบช่วงเวลา (ทั้งหมด/24 ชม./7 วัน/30 วัน/90 วัน/เดือนนี้/กำหนดเอง) เขียนซ้ำอย่างน้อย 2 ที่ (Events, Analytics) | สกัดเป็น `app-time-range-chips` ใน `shared/components/` |

### 4.4 ความสวยงาม / รายละเอียดภาพ

| ลำดับ | หน้า | ประเด็น |
|------|------|---------|
| 1 | `/app/cameras/list` | แบนเนอร์ข้อมูล: ข้อความชิดขวา เหลือช่องว่างยาวหลังไอคอน — จัด `justify-content: flex-start` |
| 2 | `/app/pipelines` | chip «กำลังเชื่อมต่อ…» ลอยเดี่ยวมุมขวาบนแถว KPI ดูหลุด — ย้ายเข้า header `[live]` slot ของ `app-page-header` |
| 3 | `/app/ai-studio/datasets` | ชื่อการ์ด truncate «People D…» ไม่มี tooltip — เพิ่ม `matTooltip` ชื่อเต็ม |
| 4 | `/app/analytics` | กราฟ stacked area มีจุดข้อมูลเดียวลอยกลางกราฟ (ข้อมูลน้อย) — เมื่อ datapoint < 3 ให้แสดง empty-state ในการ์ดกราฟ («ข้อมูลยังไม่พอสรุปแนวโน้ม») แทนแกนเปล่า |
| 5 | `/app/users` | คอลัมน์ «ลงทะเบียนใบหน้า» มี 3 ไอคอน action ปนสถานะ (ลิงก์, ยกเลิก) — ควรแยก action ออกจาก status chip ให้อ่านง่าย |

### 4.5 สิ่งที่ตรวจแล้ว **ดีอยู่แล้ว** (คงมาตรฐานไว้)

- ไม่มีข้อความไทย hardcode ใน template แม้แต่ไฟล์เดียว (ตรวจด้วย PCRE `[\x{0E01}-\x{0E5B}]` — 0 ไฟล์) ✅
- ทุก dialog ที่มี `MatDialogRef` ใส่ host class `ivap-m3-native` ครบ ✅
- ไม่มี `mat-paginator` ตรง (ใช้ `app-ivap-paginator` หมด) ✅ · ไม่มี hardcode สี tailwind (`bg-blue-*` ฯลฯ) ✅
- `app-page-header` 24 หน้า / `app-empty-state` 18 หน้า / skeleton ครบหน้า list หลัก ✅
- Superadmin/tenant ใช้ dark theme + gradient title + chrome-bar เดียวกันทั่วระบบ — ภาพรวมสวยสม่ำเสมอ ✅

### ดำเนินการแล้ว (รอบ 4 — 2 ก.ค. 2569) ✅

| ลำดับ | รายการ | ไฟล์หลัก | ผลยืนยัน |
|------|--------|----------|----------|
| 1 | ช่องค้นหา 0px หน้ากล้อง — **root cause: Tailwind `min-w-*` (@layer utilities) แพ้ `.mat-mdc-form-field{min-width:0}` ของ Material (unlayered)** → เพิ่ม guard unlayered + `flex-wrap` บน `.ivap-filter-toolbar` | `material-alignment.scss` | ช่องค้นหากลับมาเต็มความกว้าง (ภาพรอบยืนยัน) |
| 2 | `mat-label` ตัวกรอง 3 ช่องหน้ากล้อง (โปรโตคอล/เปิดใช้งาน/การเชื่อมต่อ — ใช้ key เดิมที่มีอยู่แล้ว) | `camera-list.component.html` | `field-no-label` = 0 |
| 3 | `mat-label` select เสียงต่อชนิดเหตุการณ์ 7 ช่อง + key ใหม่ `SETTINGS.SOUND_LABEL` | `settings-notifications.component.html`, i18n | `field-no-label` = 0 |
| 4 | superadmin/models: **คอลัมน์บริษัท + filter บริษัท + ช่องค้นหา** — backend เพิ่ม `AIModelSuperadminListItem.company_name` (outerjoin Company) | `superadmin_service.py`, `vision_schema.py`, `superadmin.py`, `global-models.component.*` | API คืน `company_name` จริง + ภาพยืนยันคอลัมน์/ตัวกรอง |
| 5 | i18n หน้า algorithms: `ALGORITHMS.FEATURED` + `ALGORITHMS.AVAILABLE_COUNT` («อัลกอริทึมแนะนำ», «อัลกอริทึมพร้อมใช้ {n} แบบ») | `algorithm-store.component.html`, i18n | ภาพยืนยันเป็นไทย |
| 6 | KPI superadmin-companies → `app-kpi-grid` + `app-statistics-card` (สไตล์เดียวกับ tenant) | `company-management.component.*` | ภาพยืนยัน icon tile + แถบสี |
| 7 | บันทึกกติกา **«ทุก mat-form-field ต้องมี `<mat-label>`»** + gotcha «Tailwind `min-w-*` ใช้กับ mat-form-field ไม่ได้» | `docs/frontend-ui-chrome.md` § Form fields | — |

**ผล audit หลังแก้:** **0/34 หน้ามี warn/error** (จาก 2/34) · gates: prod build ✅ · vitest ✅ · i18n:check ✅ (2,782 keys) · ruff ✅ · ESLint ไฟล์ที่แก้ 0 errors

**ยังไม่ทำในรอบนี้ (รอบถัดไป):**
- ตำแหน่ง view-toggle มาตรฐานเดียว (pipelines อยู่ header actions ต่างจาก cameras/events — ต้องตัดสินใจ UX ก่อนย้าย)
- Refactor `pipeline-dialog` (1,813 บรรทัด) / สกัด `app-time-range-chips` / Featured ซ้ำกับ grid หน้า algorithms
- Empty-state ในกราฟ analytics เมื่อ datapoint < 3

---

| ระดับ | จำนวน | ความหมาย |
|-------|-------|----------|
| **บั๊ก (ต้องแก้)** | 2 | แสดง error ผิดรูปแบบ / tooltip ค้าง |
| **P0 UX (ก่อน go-live)** | 8 หน้า | ชิด/ไม่สม่ำเสมอ/ปุ่มเล็ก/ภาษาปน |
| **P1 ปรับปรุง** | 10+ | toolbar แน่น, onboarding บัง, empty state |
| **ปกติ (ไม่ต้องรีบ)** | 7 หน้า | ไม่พบปัญหาโครงสร้างชัด |

**หมายเหตุ:** ปุ่ม **Save / เพิ่ม** ที่ automation รายงานว่า `disabled` ส่วนใหญ่เป็น **พฤติกรรมถูกต้อง** (disabled จนกว่าจะแก้ฟอร์ม) — ไม่นับเป็นบั๊ก

---

## บั๊กที่พบจริง (แก้ก่อน)

### 1. Settings → Data Integration — toast แสดง `[object Object]`

![settings-integration](./ui-audit-screenshots/settings-integration.png)

- **อาการ:** มุมขวาบนมี toast สีแดงข้อความ **`[object Object]`** ตอนเปิดหน้า
- **สาเหตุที่เป็นไปได้:** `toastr.error(err.error?.detail)` ใน `integration-routing-panel.component.ts` — FastAPI บาง endpoint ส่ง `detail` เป็น **array/object** (validation error) ไม่ใช่ string
- **แก้แนะนำ:** ใช้ helper แปลง detail → string (เช่น `formatApiError(err)`) ทุกจุดใน integration panel
- **ความรุนแรง:** สูง (ลูกค้า enterprise เห็นทันที)

### 2. Tooltip «เพิ่มเติม» ค้างหลายหน้า

พบ tooltip ข้อความ **«เพิ่มเติม»** ลอยค้างใกล้ไอคอน settings มุมขวาบน บนหลายหน้า (locations, settings-notifications, live-stream, settings-integration)

- **อาการ:** tooltip ไม่หายหลัง hover ออก — รบกวนการอ่าน / ดูไม่เป็นมืออาชีพ
- **แก้แนะนำ:** ตรวจ `matTooltip` บนปุ่ม settings ใน tenant layout; ปิด tooltip เมื่อ route change หรือใช้ `matTooltipShowDelay` + ไม่ให้ค้าง

---

## P0 — หน้าลูกค้า PPE (ควรปรับก่อน go-live)

### `/login`

| หัวข้อ | สถานะ | แนะนำปรับ |
|--------|--------|-----------|
| ปุ่มเข้าสู่ระบบ disabled จนกรอกครบ | ถูกต้อง | — |
| Hero ซ้าย vs ฟอร์มขวา | โอเค | ตรวจ mobile: ฟอร์มอาจยาวลงมาก |

### `/app/dashboard`

| หัวข้อ | สถานะ | แนะนำปรับ |
|--------|--------|-----------|
| Onboarding modal «Welcome to IVAP» | **บังเนื้อหา** | ครั้งแรกเข้าใช้ modal บัง KPI ทั้งหน้า — ควรจำ «ปิดแล้ว» ใน localStorage หรือย้ายเป็นแถบ checklist แบบ pipelines |
| ภาษา modal อังกฤษ vs หน้าหลักไทย | ไม่สม่ำเสมอ | แปล modal / checklist เป็นไทยให้ตรง `th.json` |
| ตัวกรองช่วงวัน | ✅ แก้แล้ว | `mat-label` + `RANGE_PERIOD` + `ivap-filter-toolbar` (มิ.ย. 2569) |
| ปุ่มรีเฟรชไม่กึ่งกลาง | ✅ แก้แล้ว | ย้ายไป `ivap-page-toolbar` + `mat-icon-button` |

### `/app/locations`

| หัวข้อ | สถานะ | แนะนำปรับ |
|--------|--------|-----------|
| ตารางเรียบง่าย | ใช้ได้ | พื้นที่ว่างล่างมาก — พิจารณา empty illustration ถ้าไม่มี location |
| Tooltip ค้าง | บั๊ก | ดูข้อ 2 ด้านบน |

### `/app/cameras/list`

| หัวข้อ | สถานะ | แนะนำปรับ |
|--------|--------|-----------|
| แถบตัวกรอง | **แน่น** | ช่องค้นหา + 3 dropdown + saved views + Ping + บันทึกตัวกรอง + สลับมุมมอง + เพิ่มกล้อง — แนะนำ wrap บรรทัดที่ 2 หรือย่อ «มุมมองที่บันทึก» เป็นไอคอน |
| Chip «8 ไปป์ไลน์ · รัน 1» | **คลิกเล็ก** (~69×15px) | เปลี่ยนเป็น `mat-chip` / ปุ่ม min-height 32px ตาม M3 touch target |
| สถานะ «เปิดใช้งาน» + «ออฟไลน์» | สับสน | แยกคอลัมน์ «เปิดใช้งาน (config)» vs «การเชื่อมต่อ (ping)» หรือใช้ไอคอน + tooltip |
| Breadcrumb | คอนทราสต์ต่ำ | ใช้ `--mat-sys-on-surface-variant` ให้อ่านง่ายขึ้น |

### `/app/pipelines` (หัวใจ PPE)

| หัวข้อ | สถานะ | แนะนำปรับ |
|--------|--------|-----------|
| ภาษา | **ปน EN/TH** | ปุ่ม «Create from Preset» ควรเป็นไทย (เช่น «สร้างจากเทมเพลต») คู่กับ «สร้างไปป์ไลน์ใหม่» |
| Onboarding checklist (3/4) | ดี | สอดคล้อง go-live — ลิงก์ขั้น 4 แจ้งเตือนควรเด่น |
| คอลัมน์ Stream URL | **ยาวเกิน** | URL `browser://...` ดันแถว — ใช้ truncate + copy เท่านั้น (มี copy แล้ว แต่ความกว้างคอลัมน์ยังกินพื้นที่) |
| ชื่อกล้องในแถว (ลิงก์เล็ก) | **คลิกเล็ก** | ขยาย hit area ของลิงก์ชื่อกล้อง / chip |
| ปุ่มสร้างไปป์ไลน์ | ใช้ได้ | automation ไม่จับ dialog — ตรวจด้วยมือ: เปิด dialog 3 ขั้นได้ปกติ (ปุ่มไม่ disabled) |
| KPI grid Running/Stopped/Error (clickable filter) | ดี | — |

### `/app/live/:pipelineId`

| หัวข้อ | สถานะ | แนะนำปรับ |
|--------|--------|-----------|
| Sidebar highlight | **สับสน** | อยู่หน้า Live แต่ sidebar ไฮไลต์ «ไปป์ไลน์» (by design) — เพิ่ม breadcrumb ชื่อ pipeline ให้ชัด |
| กล้อง browser | ข้อความ error แดง | «เข้าถึงกล้องไม่ได้» ถูกต้องใน headless — ลูกค้าต้องกด «เริ่มส่งภาพ» + อนุญาต webcam |
| ป้าย «รอสัญญาณ» สีแดง | ทำให้ตกใจ | ใช้สี neutral/warning แทน error red เมื่อยังไม่มีเฟรม |
| การ์ดล่าง 4 ใบ | ถูกตัด | เพิ่ม padding ล่าง main หรือ scroll ใน panel |

### `/app/events`

| หัวข้อ | สถานะ | แนะนำปรับ |
|--------|--------|-----------|
| แถบเวลา + preset | **ชิด** | ข้อความ «จำกัดรายการให้อยู่ในช่วงเวลา…» ชิดปุ่มช่วงเวลา — เพิ่ม `margin-top` |
| การ์ดสรุป 4 ใบ | padding ล่างแคบ | เพิ่ม `--ivap-m3-space-panel` ด้านล่างการ์ด |
| Dropdown Pipeline/Status | label ไม่สม่ำเสมอ | บางตัว label บน บางตัวใน placeholder — ใช้ `ivapField="toolbar"` + label เหมือนกัน |
| ฟังก์ชัน | ใช้ได้ | การ์ดมี snapshot + bbox — ดี |

### `/app/settings/notifications`

| หัวข้อ | สถานะ | แนะนำปรับ |
|--------|--------|-----------|
| เมนู settings ซ้าย | **ชิด** | รายการแนวตั้งแน่น — เพิ่ม `gap` ใน settings nav |
| ผู้รับอีเมล (SMTP ปิด) | **ฟิลด์ไม่ชัด** | เมื่อปิด SMTP ช่อง recipients ดูเหมือนหาย — แสดง disabled state + ข้อความ «เปิด SMTP ก่อน» |
| ปุ่มบันทึก disabled | ถูกต้อง | จนกว่าจะแก้ค่า |
| ทดสอบช่องทาง | ครบ | LINE / Webhook / Email / Telegram / Discord — ดี |

### `/app/live/overview`

| หัวข้อ | สถานะ | แนะนำปรับ |
|--------|--------|-----------|
| ความสูงการ์ดบน | **ไม่เท่ากัน** | การ์ด «หมวด» สูงกว่า Video wall / Playback — จัด grid `align-items: stretch` หรือ fixed min-height |
| รายการ pipeline | scroll ซ้อน | list ยาวในการ์ด + scroll หน้า — พิจารณา max-height + scroll เดียว |
| ปุ่ม «เปิดดูสด» เทา | ถูกต้อง | pipeline stopped — เพิ่ม tooltip «ต้อง Start pipeline ก่อน» |

---

## P1 — ควรปรับหลัง P0

| หน้า | ประเด็น |
|------|---------|
| `/app/analytics` | ปุ่มส่งออก PDF disabled จนมีข้อมูล — โอเค; ตรวจ label กรองวันที่ |
| `/app/users` | ตัวกรองไม่มี label; ปุ่มเพิ่มผู้ใช้ disabled จนกด (ปกติ) |
| `/app/ai-models` | ปุ่ม «ทดสอบโมเดล» disabled หลายแถว — ตรวจว่า disable เมื่อไม่มีสิทธิ์หรือ model ไม่พร้อม; ควรมี tooltip |
| `/app/company` | ปุ่มบันทึก disabled จนแก้ — ปกติ |
| `/app/settings/ai` | เหมือน settings อื่น — spacing nav |
| `/app/settings/integration` | ฟอร์ม «สร้างปลายทาง» ยาว แสดงถาวร — ควรซ่อนใน expansion / dialog หลังกด «เพิ่ม»; แก้ toast บั๊ก |
| `/app/live/playback` | paginator ไม่มี label (false positive ทั่วไป) |
| Superadmin companies/users | ตัวกรองค้นหาไม่มี `mat-label` — เพิ่ม label หรือ placeholder ชัด |

---

## P2 — หลังลูกค้าแรก / ไม่บล็อก PPE

| หน้า | ประเด็น |
|------|---------|
| `/app/ai-studio/datasets` | หน้าโหลดได้ (automation แจ้ง server-error **false positive** — มีคำว่า «เกิดข้อผิดพลาด» ในข้อความช่วย Docker) |
| `/app/face-monitor` | ไม่พบปัญหาโครงสร้าง |
| `/app/live/wall` | ไม่พบปัญหาโครงสร้าง |
| `/app/cameras/health` | ไม่พบปัญหาโครงสร้าง |
| `/app/algorithms` | ไม่พบปัญหาโครงสร้าง |
| `/app/locations/:id/map` (E-Map) | ไม่ได้ตรวจ interaction ลากจุด — ต้องทดสอบมือ |
| Superadmin feature-flags | ไม่พบปัญหาโครงสร้าง |

---

## มาตรฐาน M3 ที่ยังไม่ครบ (ข้ามหลายหน้า)

| มาตรฐาน | ที่พบ | แนะนำ |
|---------|-------|--------|
| `ivapField="toolbar"` + label | events, cameras, pipelines, superadmin tables | เพิ่ม `mat-label` หรือ `aria-label` ให้ทุกช่องใน `.ivap-filter-toolbar` |
| Touch target ≥ 24px | chips ลิงก์ใน table | min-height 32px สำหรับลิงก์ในแถว |
| ภาษาไทยครบ | pipelines preset, dashboard modal, command palette | แปล key ใน `th.json` |
| Error message | integration | `formatApiError()` แทน `detail` ดิบ |

---

## หน้าที่ผ่านการตรวจ (ไม่มี warn/error โครงสร้าง)

- `/app/live/overview` — มีข้อเสนอ layout ด้านบน
- `/app/live/wall`
- `/app/face-monitor`
- `/app/cameras/health`
- `/app/algorithms`
- `/app/locations/:id/map` (โหลดได้)
- `/superadmin/feature-flags`

---

## ลำดับแก้ที่แนะนำ (สำหรับทีม dev)

1. **แก้ toast `[object Object]`** — `integration-routing-panel.component.ts` (+ helper ร่วม)
2. **แก้ tooltip ค้าง «เพิ่มเติม»** — tenant layout
3. **Pipelines:** แปล «Create from Preset» + ขยาย click target chip กล้อง
4. **Cameras:** แยกสถานะ config vs ping + toolbar wrap
5. **Events:** spacing แถบเวลา + label ตัวกรอง
6. **Dashboard:** onboarding ไทย + ไม่บังทุกครั้งที่ refresh (ถ้าเคยปิดแล้ว)
7. **Settings notifications:** SMTP off state ชัดเจน
8. **Live stream:** สีป้าย «รอสัญญาณ» + padding การ์ดล่าง

---

## Checklist ทดสอบมือ (หลังแก้)

- [ ] Login → locations → เพิ่ม location → กล้อง → ping → pipeline จาก preset → start → live 5 นาที
- [ ] Events มีรูป + เปลี่ยนสถานะ
- [ ] Settings notifications → test LINE/webhook สำเร็จ ไม่มี toast แปลก
- [ ] เปิด settings integration ไม่มี `[object Object]`
- [ ] ลอง viewport **1280×800** — toolbar ไม่ clip
- [ ] Light theme 1 รอบ (`data-theme=light`)

---

## เอกสารที่เกี่ยวข้อง

- [audit-หน้าจอทั้งระบบ.md](./audit-หน้าจอทั้งระบบ.md) — ฟังก์ชันทุกหน้า
- [frontend-ui-chrome.md](./frontend-ui-chrome.md) — มาตรฐาน M3
- [checklist-ก่อนลูกค้าเจ้าแรก-SaaS-PPE.md](./checklist-ก่อนลูกค้าเจ้าแรก-SaaS-PPE.md)
