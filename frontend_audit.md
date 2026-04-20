# Frontend Architecture Audit — AI VISION Platform

> **รีวิวล่าสุด:** 2026-04-20 (เทียบกับโค้ดในรีโป)  
> **รอบก่อน:** 2026-04-19 — รายการหลายข้อ **แก้แล้ว** ดูตารางด้านล่าง

---

## สรุปเทียบรอบ 2026-04-19 → 2026-04-20

| หัวข้อ (audit เดิม) | สถานะ |
|---------------------|--------|
| Dashboard progress bar นิ่ง 75% | **แก้แล้ว** — `cameraProgressPct()` + `[style.width.%]` จากข้อมูล; ใช้ `totalCameras` สำหรับตัวหาร |
| ลบ pipeline แบบ `update(is_active)` / ไม่มี `delete()` | **แก้แล้ว** — `DELETE /api/v1/pipelines/{id}` + `pipelineService.delete()` |
| Analytics ไม่มี debounce / memory leak | **แก้แล้ว** — `debounceTime(400)` + `distinctUntilChanged` + `takeUntilDestroyed` |
| Playback ไม่มี error handling / `<video>` ดิบ | **แก้แล้ว** — `app-media-player` + `(html5Error)` → `onVideoError()` และสถานะโหลด |
| `getRecordings` เป็น `any[]` | **แก้แล้ว** — คืน `Observable<RecordingListResponse>` |
| `confirm()` ลบ pipeline | **แก้แล้ว** — `ConfirmDialogComponent` + แจ้งเตือนเมื่อ pipeline **running** |
| Video wall ไม่ persist / แค่ 4 ช่อง | **แก้แล้ว** — layout **1×1 / 2×2 / 3×3** + `localStorage` (รวม migration จาก key เดิม) |
| Dashboard ไม่ auto-refresh | **แก้แล้ว** — `interval(60_000)` + `takeUntilDestroyed` รีเฟรชข้อมูล |
| Face monitor template ยาวใน TS | **แก้แล้ว** — แยก `face-monitor.component.html` |
| Events ไม่มีค้นหา / Camera ไม่มี search | **แก้แล้ว** — `event-list`: `q` ส่ง API + client filter; `camera-list`: `filteredCameras` |

**ยังเปิด / ควรปรับ:** Live stream แสดง **FPS จริง** แบบ smooth (ถ้าต้องการ), สีกราฟรวมศูนย์ `ChartThemeService` บางหน้า, ปุ่ม/ข้อความ toastr บางจุดยัง EN, Video wall **loading ต่อ slot** (อาจมีบาง state แล้ว — ตรวจซ้ำเมื่อแตะ), Pipeline list **sort/filter** คอลัมน์, Playback **ความเร็ว / คลิปถัดไป** ตามแผน enhancement

---

## ภาพรวมสถาปัตยกรรม

| รายการ | สถานะ |
|--------|--------|
| Framework | **Angular 21** (Standalone, Zoneless) — ดู `package.json` |
| CSS | TailwindCSS v4 + SCSS variables (Cyber theme) |
| State | Angular Signals + `computed` |
| HTTP | `HttpClient` + auth interceptor |
| Real-time | `WebSocketService` (events / stream แยก path) |
| i18n | `@ngx-translate/core` (th/en) |
| Charts | ngx-echarts; `ChartThemeService` ใช้ร่วม Dashboard/Analytics |
| UI | Angular Material (MDC) |

---

## จุดแข็ง (ยังคงใช้ได้)

1. **Signals** — reactive state ชัด, ลด `BehaviorSubject` ที่ไม่จำเป็น  
2. **Lazy routes** — `loadComponent()` กระจาย bundle  
3. **Canvas streaming** — Live / Video wall / Face monitor ผ่าน `app-media-player` + blob→canvas ลด flicker  
4. **WebSocket** — reconnect แบบ exponential backoff (1s…30s)  
5. **Design** — ตัวแปร CSS, `cyber-border`, ใช้ `ConfirmDialog` / `SkeletonLoader` ร่วมกัน

---

## รายการที่ยังเปิด (frontend)

| # | หัวข้อ | รายละเอียด |
|---|--------|------------|
| A | **Pipeline list** | ยังไม่มี **sort** คอลัมน์ (ชื่อ, สถานะ) / ตัวกรองข้อความ (มีแยก running/stopped เป็นตัวเลข) |
| A | **Live / FPS** | ยังเน้น **frame count / เวลา** — หากต้องการ “FPS จอละ ~15” ต้องคำนวณหน้าต่างเลื่อน 1s |
| A | **Charts** | รวม palette กับ `ChartThemeService` ทุกกราฟ (ลดสี hardcode ซ้ำ) |
| A | **i18n** | Toastr/ปุ่มบางส่วน (เช่น start/stop pipeline) อาจยัง EN — รวมคีย์ใน `en.json`/`th.json` |
| A | **Video wall** | ตรวจสอบ **loading ต่อช่อง** ครบทุก layout (1/4/9) ตาม UX ที่ต้องการ |
| A | **Playback** | ควบคุมความเร็ว, auto-next clip, shortcut keyboard — ตาม `gap_analysis` ถ้ายังไม่ครบ |

---

## ตารางฟีเจอร์ (อัปเดต)

| ฟีเจอร์ | สถานะ | หมายเหตุ |
|---------|--------|-----------|
| Playback — heatmap / scrub บนไทม์ไลน์ | ตรวจกับ `playback` + `gap_analysis` | อาจมีบางส่วนแล้ว (โปรเจกต์ระบุใน gap) |
| Playback — 0.5x/1x/2x, clip ถัดไปอัตโนมัติ | เปิด / บางส่วน | ดู implementation ปัจจุบัน |
| Video wall — layout หลายแบบ | มี 1×1, 2×2, 3×3 + localStorage | — |
| Dashboard — poll + WS toasts | มี interval 60s + WS detection | ไม่ใช่ “counter pending ล้วนๆ จาก WS” |
| Events — ค้นหา `q` | มี | รวม payload text ฝั่ง API |
| Camera list — ค้น/กรอง | มี | client-side ชื่อ, URL, protocol, online |
| Pipeline — sort/filter ตาราง | ยังไม่มี | ดูบรรทัด “ยังเปิด” |
| หน้า 404 / 500 | มี | `not-found` / `server-error` |
| i18n | ส่วนใหญ่ | บาง toastr/สตริงยัง hardcode |

---

## แผนลำดับความสำคัญ (แก้ตามรอบนี้)

**P1 — UX รายการ**  
- Pipeline: ตัวกรอง + เรียงตามสถานะ/ชื่อ (Mat sort หรือ `computed` sort)

**P2 — ขัดเกลา**  
- รวมข้อความ toastr/ปุ่ม critical เป็น i18n  
- กราฟ: อ้าง `ChartThemeService` ให้ครอบคลุม

**P3 — Enhancement**  
- Live FPS แบบ window 1 วินาที (ถ้าต้องการ)  
- Playback speed / คีย์ลัด / auto-next

---

*เอกสารนี้แทนการ “ลบ” รายการที่แก้แล้วออกทั้งหมดโดยไม่อ้าง — ย้ายไปตารางสรุปด้านบนเพื่อไม่ซ้ำงาน dev*
