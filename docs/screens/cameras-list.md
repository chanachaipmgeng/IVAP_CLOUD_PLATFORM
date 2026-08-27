# กล้อง — รายการ — `cameras-list`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`cameras-list`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/cameras-list.png`  
**Hub route:** `/app/cameras/list` (redirect จาก `/app/cameras`) · **PPE P0:** ขั้นที่ 2

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `cameras-list` |
| **Route** | `/app/cameras/list` |
| **Role** | `tenant` |
| **Priority** | **P0** |
| **Auth** | tenant |
| **Layout shell** | `tenant-layout` + Cameras hub (section rail: list / health) |
| **Component หลัก** | `camera-list.component.ts` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

ลงทะเบียนและจัดการแหล่งวิดีโอ (RTSP, HTTP, HLS, file, browser) — ทดสอบ reachability (ping) และเชื่อมไป pipeline

**PPE:** กล้อง RTSP/IP หรือ browser webcam สำหรับจุดตรวจ PPE

---

## 3. โครงสร้าง UI

```
app-setup-checklist (optional)
page header + เพิ่มกล้อง
├── saved-views-bar
├── ivap-filter-toolbar: search, protocol, status, connectivity
├── view-toggle (list / grid)
├── table หรือ grid cards
│   preview thumbnail, ping indicator, pipeline chips
└── app-ivap-paginator
Dialogs: CameraDialogComponent, CameraPreviewDialogComponent
```

| ฟีเจอร์ | รายละเอียด |
|---------|------------|
| Grid/Table | `IVAP_VIEW_LIST_GRID` |
| Ping | batch/single — `CameraService.ping` |
| Pipeline chip | `mat-stroked-button` → `/app/pipelines?camera_id=` |
| Preview | snapshot บนการ์ด + preview dialog |
| Error state | `loadError` + retry (ไม่สับกับ empty) |

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| เพิ่มกล้อง | คลิก | `CameraDialogComponent` |
| Ping | จากแถว/การ์ด | สถานะ online/offline |
| Preview | คลิก thumbnail | `CameraPreviewDialogComponent` |
| Chip pipeline | คลิก | กรอง pipelines ตามกล้อง |
| กรอง/ค้นหา | toolbar | debounce search, protocol, active, connectivity |
| Saved views | บันทึก/โหลด | filter preset ต่อ user |

---

## 5. User flows

### PPE happy path

1. หลังสร้าง location → **กล้อง** → เพิ่มกล้อง
2. เลือก protocol (RTSP URL หรือ `browser` สำหรับ demo)
3. ผูก location, เปิด `is_active`
4. Ping → ต้อง online (หรือ browser พร้อม ingest)
5. ไป [pipelines.md](./pipelines.md) — deep link `?camera_id=` / `?newPipelineCamera=`

### Edge cases

| กรณี | พฤติกรรม |
|------|----------|
| แก้ stream URL | แจ้ง pipelines ที่รันอยู่อาจ stop |
| Browser camera | ต้องเปิด live stream + ingest strip |
| ไม่มีสิทธิ์เพิ่ม | `canAddCamera` จาก role/quota |

---

## 6. ฟอร์ม / Validation

`CameraDialogComponent`: name, protocol, url, location_id, credentials, is_active ฯลฯ (ตาม protocol)

---

## 7. API / Services

| การกระทำ | Endpoint | Service |
|----------|----------|---------|
| List (paginated) | GET `/api/v1/cameras` | `CameraService.list` |
| CRUD | POST/PUT/DELETE `/cameras` | `CameraService` |
| Ping | POST `/cameras/{id}/ping` | `CameraService.ping` |
| Preview image | GET snapshot URL | `resolveApiMediaUrl` |
| Pipeline stats | GET pipelines by camera | `PipelineService` |

---

## 8. Guards / Redirects

Cameras routes ใน `cameras.routes.ts` — list เป็น default child

Deep-link ไป pipelines: `?camera_id=`, `?newPipelineCamera=`, `?prefill_algorithm=` — ดู [ไปป์ไลน์-UX-และ-ROI.md](../ไปป์ไลน์-UX-และ-ROI.md)

---

## 9. Feature flags

ไม่ซ่อนหน้ารายการกล้อง — health เป็น P1 แยก route

---

## 10. i18n

`CAMERAS.*`, `PING.*`, toolbar keys, `TOAST.*`

---

## 11. Responsive

Mobile: filter toolbar แนวตั้ง (`mobile-layout.scss`); grid 1 col; chip สูง ≥32px

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `cameras-list.png` | ~1184×814 (#main-content) | แนะนำแสดง ping + snapshot บนการ์ด |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist (PPE P0)

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| เพิ่ม RTSP/browser กล้อง | ☑ | |
| Ping แสดงผล | ☑ | audit: ping + snapshot |
| Chip → pipelines | ☑ | |
| Preview โหลดภาพ | ☑ | |
| Mobile filters | ☑ | |

---

## 14. Known gaps / backlog

- แยกคอลัมน์ config vs ping ใน table (P1 UX จาก ui-audit)
- Browser ingest หน้าแยก `/cameras/ingest/:feedId` — ดู Product Hub ถ้าเพิ่ม id
