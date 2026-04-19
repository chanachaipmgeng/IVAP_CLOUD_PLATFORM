# Frontend Architecture Audit — AI VISION Platform
> วิเคราะห์ ณ วันที่ 2026-04-19

---

## ภาพรวมสถาปัตยกรรมฝั่งหน้าจอ

| รายการ | สถานะ |
|--------|--------|
| Framework | Angular 18+ (Standalone Components, Zoneless) |
| CSS | TailwindCSS + Custom SCSS variables (Cyber Dark Theme) |
| State Management | Angular Signals (`signal`, `computed`) |
| HTTP | HttpClient + Auth Interceptor |
| Real-time | WebSocket (custom `WebSocketService`) |
| Translation | `@ngx-translate/core` (th/en) |
| Charts | ngx-echarts |
| UI Library | Angular Material (MDC) |

---

## 🟢 จุดแข็ง — สิ่งที่ทำได้ดี

### 1. ใช้ Angular Signals อย่างสม่ำเสมอ
- ทุก component ใช้ `signal()` + `computed()` แทน RxJS `BehaviorSubject` ทำให้ change detection มีประสิทธิภาพ (Zoneless)
- `forkJoin` + `finalize` สำหรับ parallel loading pattern ถูกต้อง

### 2. Lazy Loading ครบทุก Route
- ทุก route ใช้ `loadComponent()` → ลด initial bundle ได้ดี

### 3. Canvas-based Video Streaming
- `live-stream`, `video-wall`, `face-monitor` ใช้ Canvas + double-buffer pattern ป้องกัน flicker

### 4. WebSocket Auto-Reconnect
- `WebSocketService` มี exponential backoff retry (1s → 30s max) ✅

### 5. Design System ครบถ้วน
- CSS variables (cyber dark theme) สอดคล้องทั้ง app
- shared components: skeleton-loader, empty-state, confirm-dialog

---

## 🔴 ปัญหาสำคัญ — ควรแก้ไขเร่งด่วน

### 1. Dashboard stat cards มี hardcoded progress bar width
```html
<!-- dashboard.component.html L37 — ค่าคงที่ 75% ไม่ใช่ค่าจริง -->
<div style="width: 75%; background: var(--accent-cyan);"></div>
```
**ผลกระทบ:** Bar progress ไม่สะท้อนข้อมูลจริง ทำให้ UI ดูผิดพลาด
**แนวทาง:** คำนวณ % จาก `cameraCount / maxCapacity` หรือ relative to all cameras

---

### 2. `deletePipeline()` ใช้ `update(id, { is_active: false })` แทน delete จริง
```typescript
// pipeline-list.component.ts L140 — ไม่ใช่ delete จริง
this.pipelineService.update(id, { is_active: false } as any)
```
**ผลกระทบ:** Pipeline ไม่ถูกลบออกจากระบบ ยังคงมีข้อมูลค้างอยู่ในฐานข้อมูล
**แนวทาง:** ใช้ `pipelineService.delete(id)` หาก API รองรับ

---

### 3. `filterForm.valueChanges` ใน Analytics ไม่มี debounce
```typescript
// analytics.component.ts L101-107 — trigger ทุก keystroke
this.filterForm.valueChanges.subscribe((vals) => {
  this.loadAnalyticsData(); // API call ทุกครั้ง!
});
```
**ผลกระทบ:** เกิด API call ซ้ำซ้อนเมื่อพิมพ์ใน filter fields
**แนวทาง:** ใช้ `debounceTime(400)` + `distinctUntilChanged()`

---

### 4. Playback component ไม่มีการจัดการ Video Error
```typescript
// playback.component.html L88-95 — ไม่มี error/loading state บน <video>
<video controls autoplay [src]="currentVideoUrl">
  Your browser does not support HTML video.
</video>
```
**ผลกระทบ:** ถ้าไฟล์วิดีโอโหลดไม่ได้ ผู้ใช้จะเห็น element ว่างเปล่า ไม่มี error message
**แนวทาง:** เพิ่ม `(error)="onVideoError()"` + แสดง fallback UI

---

### 5. `CameraService.getRecordings()` ส่งคืน `Observable<any[]>` 
```typescript
// camera.service.ts L84-88 — ไม่มี type safety
getRecordings(cameraId: string, date: string, companyId?: string): Observable<any[]>
```
**ผลกระทบ:** ไม่มี TypeScript type checking; ควรใช้ `Observable<RecordingChunk[]>`

---

### 6. `confirm()` ใน pipeline-list ใช้ browser native dialog
```typescript
// pipeline-list.component.ts L139
if (!confirm('Are you sure you want to delete this pipeline?')) return;
```
**ผลกระทบ:** UX ไม่สอดคล้องกับ design system (ควรใช้ `MatDialog` หรือ `ConfirmDialogComponent` ที่มีอยู่แล้ว)

---

## 🟡 ควรปรับปรุง — ประสิทธิภาพและ UX

### 7. Video Wall — ไม่จำ layout state
```typescript
// video-wall.component.ts L77
slotIds = signal<string[]>(['', '', '', '']);
```
**ปัญหา:** refresh หน้าแล้ว slot การตั้งค่าหายหมด
**แนวทาง:** persist ด้วย `localStorage` หรือ `sessionStorage`

---

### 8. Dashboard ไม่มี Auto-refresh
```typescript
// dashboard.component.ts L50 — load ครั้งเดียวตอน init
ngOnInit(): void { forkJoin({...}).subscribe() }
```
**ปัญหา:** ข้อมูลไม่อัปเดตอัตโนมัติ ต้อง reload หน้าเพื่อดูข้อมูลใหม่
**แนวทาง:** เพิ่ม `interval(60000)` auto-refresh หรือปุ่ม manual refresh

---

### 9. Live Stream — ไม่มี FPS counter จริง
```typescript
// live-stream.component.ts L63-64
framesReceived = signal(0);
lastFrameAt = signal<Date | null>(null);
```
**ปัญหา:** แสดงแค่ frame count ไม่แสดง FPS จริง
**แนวทาง:** คำนวณ `fps = framesInLastSecond` จาก sliding window

---

### 10. Analytics — ไม่ destroy subscription จาก `filterForm.valueChanges`
```typescript
// analytics.component.ts L101 — subscribe แต่ไม่ unsubscribe!
this.filterForm.valueChanges.subscribe(...)
```
**ปัญหา:** Memory leak เมื่อออกจากหน้า Analytics
**แนวทาง:** ใช้ `takeUntilDestroyed(this.destroyRef)` หรือ `pipe(takeUntil(destroy$))`

---

### 11. Playback overlay แสดง camera ID แทน camera name
```html
<!-- playback.component.html L101 — แสดง ID ไม่ใช่ name -->
{{ (cameras() | slice:0).length > 0 ? filterForm.value.cameraId : 'Camera' }}
```
**ปัญหา:** ผู้ใช้เห็น UUID ไม่ใช่ชื่อกล้อง
**แนวทาง:** หา `camera.name` จาก `cameras()` array โดยใช้ `cameraId` เป็น key

---

### 12. Face Monitor — template inline ขนาดใหญ่ใน component decorator
```typescript
// face-monitor.component.ts L49-153 — template ยาว 100+ บรรทัดใน TS file
template: `<div>...100+ lines...</div>`
```
**ปัญหา:** ยากต่อการ maintain, ไม่มี syntax highlighting ใน IDE
**แนวทาง:** แยกเป็น `face-monitor.component.html`

---

### 13. Video Wall — ไม่มี Loading indicator ต่อ Slot
```typescript
// video-wall.component.ts L239-258 — ไม่มี loading state ต่อ slot
this.subs[slot] = this.wsService.connectStream(id).subscribe(...)
```
**ปัญหา:** ผู้ใช้ไม่รู้ว่า slot กำลังเชื่อมต่ออยู่
**แนวทาง:** เพิ่ม `slotLoading = signal<boolean[]>([false, false, false, false])`

---

### 14. Charts ใน Dashboard/Analytics มี hardcoded color palette เหมือนกัน
```typescript
// dashboard.component.ts + analytics.component.ts — code ซ้ำ
const colors = ['#06b6d4', '#8b5cf6', '#f59e0b', '#10b981', '#ef4444', '#ec4899'];
```
**แนวทาง:** ย้ายไปที่ shared `chart-config.ts` หรือ `ChartConfigService`

---

## 🔵 Feature ที่ยังขาด / Incomplete

| Feature | สถานะ | หมายเหตุ |
|---------|--------|----------|
| Playback timeline slider | ❌ ไม่มี | มีแค่ list คลิก ไม่มี seek bar |
| Playback speed control | ❌ ไม่มี | ไม่มีปุ่ม 0.5x, 1x, 2x |
| Video Wall >4 slots | ❌ คงที่ 4 slots | ไม่รองรับ 2x2 / 3x3 layout |
| Dashboard real-time updates | ❌ ไม่มี | poll หรือ WebSocket subscribe |
| Events search/keyword filter | ❌ ไม่มี | มีแค่ filter by pipeline/status |
| Camera list search | ❌ ไม่มี | ต้องเลื่อนหาเอง |
| Pipeline sort/filter | ❌ ไม่มี | ไม่มี sort by status/name |
| Error 404 page | ✅ มี | `not-found.component` |
| Error 500 page | ✅ มี | `server-error.component` |
| i18n (th/en) | ⚠️ บางส่วน | บาง hardcode string ยังเป็น EN |

---

## 📋 แผนการปรับปรุง (Priority Order)

### 🚨 Priority 1 — Critical (แก้ก่อน)
1. แก้ `filterForm.valueChanges` memory leak ใน Analytics
2. เพิ่ม `debounceTime` ใน Analytics filter
3. แก้ Playback overlay camera name
4. เปลี่ยน `confirm()` เป็น `ConfirmDialogComponent`
5. Fix `getRecordings()` return type `any[]` → `RecordingChunk[]`

### ⚡ Priority 2 — Important
6. เพิ่ม video error handling ใน Playback
7. Persist Video Wall slot config ใน localStorage
8. Dashboard auto-refresh (60s interval + manual button)
9. แยก Face Monitor template ออกเป็น HTML file
10. แก้ Dashboard progress bar / ให้ใช้ข้อมูลจริง

### 💡 Priority 3 — Enhancement
11. Shared chart color config service
12. Playback timeline / seek controls
13. Video Wall loading state per slot
14. Camera list search/filter
15. Events keyword search

