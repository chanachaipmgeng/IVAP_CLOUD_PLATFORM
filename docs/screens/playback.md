# Playback — `playback`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`playback`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/playback.png`  
**Route:** `/app/live/playback` · **Priority:** **P2**

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `playback` |
| **Role** | `tenant` |
| **Layout shell** | `LiveLayoutComponent` + `LiveNavComponent` (playback tab) |
| **Component หลัก** | `frontend/apps/frontend/src/app/features/playback/playback.component.ts` |
| **Dialog** | `playback-shortcuts-dialog.component.ts` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

ดูวิดีโอบันทึกย้อนหลัง (Enterprise recording) — เลือกกล้อง/ช่วงเวลา, seek, เชื่อม event log

**PPE:** ตรวจ clip หลัง incident; เปิด events ในช่วงเดียวกับ clip

---

## 3. โครงสร้าง UI

```
LiveLayoutComponent + LiveNav
link → /app/events (query camera + date range)
filter panel (ivap-panel):
  camera, source (all|event|filesystem), search
  app-date-range-filter (max 31 days)
├── clip list (xl:w-360): grouped by day, sticky headers
│   app-ivap-paginator
└── player column:
    app-media-player html5 recording
    overlay: camera name, clip time, PLAYBACK badge
    controls: seek + event heatmap scrubber, ±10s, speed, autoplay next
    download, save frame → AI Studio dataset
seek preview popup (hover scrubber)
```

| Source | ความหมาย |
|--------|----------|
| `event` | clip จาก DB (`video_recordings`) |
| `filesystem` | ไฟล์บนดisk |
| `all` | รวมทั้งสอง |

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Camera / date | เปลี่ยน | debounce 300ms → `loadRecordings` |
| Source / search | filter | client-side + reset page |
| Clip row | คลิก | `selectChunk` → load video |
| Seek bar | drag | `currentTime`; heatmap จาก events ในวัน clip |
| Keyboard | Space, arrows, f, m, n, p, [, ], ? | ดู shortcuts dialog |
| Save frame | ปุ่ม | upload JPEG ไป dataset แรกใน AI Studio |
| Open events | link | `/app/events?camera_id&start_date&end_date` |

---

## 5. User flows

### Happy path

1. Live → Playback
2. เลือกกล้อง PPE + 7 วัน
3. เลือก clip จาก list (group ตามวัน)
4. เล่นวิดีโอ — scrubber แสดง heat จุดมี event
5. เปิด Event log ในช่วงเดียวกัน

### Edge cases

| กรณี | พฤติกรรม |
|------|----------|
| Range > 31 วัน | toast `PLAYBACK.RANGE_TOO_LONG` |
| >500 clips | banner truncated |
| ไม่มี recording | empty state |
| Video CORS/error | overlay broken + `PLAYBACK.VIDEO_ERROR` |
| ไม่มี dataset | save frame warning |

---

## 6. ฟอร์ม / Validation

`filterForm` — camera required; custom date ผ่าน `coercePresetForBoundedApi`

---

## 7. API / Services

| การกระทำ | Endpoint | Service |
|----------|----------|---------|
| Cameras | GET `/cameras` | `CameraService.list` |
| Recordings | GET `/cameras/{id}/recordings` | `CameraService.getRecordings` (limit 500) |
| Event heatmap | GET `/events` (by camera + day) | `EventService.list` |
| Save frame | POST dataset images | `AIStudioService.uploadImages` |

Video URL: `resolveApiMediaUrl(chunk.path)`

---

## 8. Guards / Redirects

ภายใต้ Live hub — แสดง section rail

---

## 9. Feature flags

Recording ต้องเปิดที่ camera/enterprise — ไม่มี UI flag แยก  
Save frame ต้องมี dataset ใน AI Studio

---

## 10. i18n

Prefix `PLAYBACK.*`, `TOAST.RECORDING_LOAD_FAIL`

---

## 11. Responsive

List + player stack บน mobile; controls wrap; seek preview fixed position

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `playback.png` | ~1184×814 (#main-content) | ต้องมี recording ใน seed (optional empty state OK) |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Camera + date load | ☑ | |
| Max 31 days | ☑ | |
| Pagination list | ☑ | ivap-paginator |
| Keyboard shortcuts | ☑ | ? dialog |
| Link to events | ☑ | query params |
| Seek heatmap | ☐ | ต้องมี events วันเดียวกับ clip |

---

## 14. Known gaps / backlog

- Fetch limit 500 — ไม่ paginate server-side
- Save frame ใช้ dataset แรกเท่านั้น — ไม่ให้เลือก
- Recording availability ขึ้นกับ infra Enterprise
