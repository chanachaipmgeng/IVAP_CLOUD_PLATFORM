# บันทึกเหตุการณ์ — `events`

**อัปเดต:** 2026-12-20  
**Product Hub:** [`events`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/events.png`  
**PPE P0:** ขั้นที่ 5

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `events` |
| **Route** | `/app/events` |
| **Role** | `tenant` |
| **Priority** | **P0** |
| **Layout shell** | `tenant-layout` (Live & Events) |
| **Component หลัก** | `event-list.component.ts` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

คลังเหตุการณ์ย้อนหลัง — ตรวจสอบการละเมิด PPE (ไม่ใส่หมวก/vest), จัดการสถานะ, ดู snapshot/clip เป็นหลักฐาน

อีเวนต์ `count_updated` มาจากกฎนับคนข้ามเส้น อีเวนต์ `smoking_detected` อาจมีชื่อคนที่จับคู่จากใบหน้าใกล้สุดในเฟรมเดียวกัน รายการต่อชื่อนั้นท้ายหัวข้อ และหน้ารายละเอียดแสดงชื่อหรือ `Unknown`

**PPE audit:** ตรวจ label จากโมเดล v1 (เช่น `head`) — หลังเทรนใหม่คาด `no_helmet` / `no_vest`

---

## 3. โครงสร้าง UI

```
KPI / statistics cards (summary counts)
saved views bar (border แยก — ui-audit)
ivap-filter-toolbar:
  date range, pipeline, status, camera, search, face mode toggle
view: cards | table
├── thumbnail (snapshot_thumbnail_url)
├── primary label + secondary hint
├── bulk checkbox + actions
live bar (WS events ใหม่) + toastr
app-ivap-paginator
EventDetailDialogComponent (lazy)
```

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| คลิกการ์ด/แถว | view detail | dialog snapshot + clip + payload; สูบบุหรี่แสดงชื่อคนที่จับคู่ |
| Bulk | handle / dismiss / delete | API batch |
| กรอง pipeline | select | แสดงเฉพาะ pipeline PPE |
| Face mode | toggle | กรอง face_recognition |
| Export | menu | CSV/range delete dialog |
| Live WS | subscribe | badge/toast เหตุการณ์ใหม่ |
| Saved views | save/load | `EnterpriseService` views |

---

## 5. User flows

### PPE happy path

1. Pipeline running + มีคนใน ROI → รอ event ใหม่ (&lt;5s จาก worker)
2. เปิด Events → เห็นการ์ดพร้อม thumbnail
3. เปิดรายละเอียด → ตรวจ snapshot + label
4. Mark handled/dismissed ตาม workflow ลูกค้า
5. ยืนยัน label ตรงกับ policy (helmet/vest/head)

### Edge cases

| กรณี | พฤติกรรม |
|------|----------|
| ไม่มี event | empty state |
| รูปโหลดช้า | thumbnail fallback |
| Bulk 500+ | paginator + select all matching |
| Query จาก playback | deep-link date/camera |

---

## 6. ฟอร์ม / Validation

Filters เป็น signals + `FormControl` search — ไม่มี submit form หลัก

Delete range dialog — ช่วงวันที่ + confirm

---

## 7. API / Services

| การกระทำ | Endpoint | Service |
|----------|----------|---------|
| List | GET `/api/v1/events` | `EventService.list` |
| Summary | counts API | ใน component init |
| Update status | PATCH bulk | `EventService` |
| Delete | DELETE bulk/range | `EventService` |
| WS live | `/events?token=` | `WebSocketService` |
| Media | snapshot/clip URLs | `resolveApiMediaUrl` |

Display helpers: `eventListPrimaryLabel`, `eventDetectionLabels`, `faceMatchesSummary`, `smokingIdentityNames`

---

## 8. Guards / Redirects

Tenant auth; navbar pending badge sync กับ events

---

## 9. Feature flags

Face mode แสดงเมื่อมี pipeline face — ไม่บังคับ PPE

---

## 10. i18n

`EVENTS.*`, `BULK.*`, date range profile `EVENTS_DATE_RANGE_PROFILE`

---

## 11. Responsive

Card grid responsive; table scroll ใน panel; filter stack mobile

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `events.png` | ~1184×814 (#main-content) | ควรมี event จาก seed/mock ถ้ามี |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist (PPE P0)

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Event จาก worker ปรากฏ | ☑ | &lt;5s |
| Thumbnail โหลด | ☑ | |
| Label PPE อ่านได้ | ☑ | audit: label head |
| Handle/dismiss | ☑ | |
| Saved views ไม่ชิด | ☑ | ui-audit r2 |
| Bulk + paginator | ☑ | |

---

## 14. Known gaps / backlog

- Label mapping โมเดล v1 vs หลังเทรน — อัปเดตใน customer doc
- Virtual scroll การ์ด — CDK scrolling มีแล้ว
