# สถานที่ — `locations`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`locations`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/locations.png`  
**PPE P0:** ขั้นที่ 1 ใน user journey (หลัง login)

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `locations` |
| **Route** | `/app/locations` |
| **Role** | `tenant` |
| **Priority** | **P0** (PPE go-live) |
| **Auth** | `authGuard` + `tenantGuard` |
| **Layout shell** | `tenant-layout` (sidebar กลุ่ม Structure) |
| **Component หลัก** | `location-list.component.ts` |
| **Guard** | — |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

จัดกลุ่มกล้องตามอาคาร/โซน/พื้นที่ — เป็นฐานก่อนลงทะเบียนกล้องและ pipeline PPE

**ผู้ใช้:** Company Admin, operator ที่ตั้งค่า site ใหม่

---

## 3. โครงสร้าง UI

```
page header (title + ปุ่มเพิ่ม)
├── skeleton / empty-state / ivap-panel table
│   columns: name, address, is_active, actions
│   actions: E-Map, edit, delete
└── LocationDialogComponent (create/edit)
```

| องค์ประกอบ | รายละเอียด |
|------------|------------|
| ตาราง | `mat-table` ใน `.ivap-panel`, scroll แนวนอนบนมือถือ |
| สถานะ | chip Active/Inactive + pulse dot |
| Empty | `app-empty-state` + CTA เพิ่มสถานที่ |
| Dialog | `LocationDialogComponent` — name, address, is_active |

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| เพิ่มสถานที่ | คลิก | เปิด dialog ว่าง |
| แก้ไข | คลิก edit | dialog มีข้อมูลเดิม |
| ลบ | คลิก delete | `ConfirmDialogComponent` → `DELETE /locations/{id}` |
| E-Map | คลิก map icon | `/app/locations/{id}/map` (P2) |
| บันทึก dialog | save | reload list |

---

## 5. User flows

### PPE happy path

1. Login → sidebar **สถานที่**
2. กด «เพิ่มสถานที่» → กรอกชื่อ (เช่น «โรงงาน A — ประตูหลัก») + ที่อยู่
3. บันทึก → แถวในตาราง
4. ต่อไป: [cameras-list.md](./cameras-list.md) — ผูกกล้องกับ location ใน camera dialog

### Edge cases

| กรณี | พฤติกรรม |
|------|----------|
| ไม่มี location | empty state |
| ลบ location ที่มีกล้องผูก | API error → toast |
| โหลด list ล้มเหลว | toast error |

---

## 6. ฟอร์ม / Validation

ใน `LocationDialogComponent` (dialog):

| Field | Rule |
|-------|------|
| name | required |
| address | optional |
| is_active | boolean |

---

## 7. API / Services

| การกระทำ | Method | Endpoint | Service |
|----------|--------|----------|---------|
| List | GET | `/api/v1/locations` | `LocationService.list` |
| Create | POST | `/api/v1/locations` | `LocationService.create` |
| Update | PUT | `/api/v1/locations/{id}` | `LocationService.update` |
| Delete | DELETE | `/api/v1/locations/{id}` | `LocationService.delete` |

---

## 8. Guards / Redirects

- ต้อง login tenant — ไม่มี deep-link query พิเศษ

---

## 9. Feature flags

ไม่มี flag เฉพาะหน้า — แสดงใน sidebar Structure เสมอ

---

## 10. i18n

Prefix `LOCATIONS.*` — `TITLE`, `ADD`, `COL_NAME`, `EMPTY_TITLE`, `ACTIVE` / `INACTIVE`, `EMAP_TOOLTIP`

---

## 11. Responsive

| Breakpoint | พฤติกรรม |
|------------|----------|
| Mobile | header stack; ตาราง `overflow-x-auto` ใน panel |
| Desktop | ปุ่มเพิ่มขวาบน |

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `locations.png` | ~1184×814 (#main-content) | มีอย่างน้อย 1 row (seed) |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist (PPE P0)

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| CRUD location ครบ | ☑ | |
| ภาษาไทย label | ☑ | |
| Empty state ชัด | ☑ | |
| ลิงก์ E-Map ทำงาน | ☑ | optional PPE |
| Mobile table scroll | ☑ | |

---

## 14. Known gaps / backlog

- PPE starter อาจใช้ location เดียว — ยังควรสร้างอย่างน้อย 1 แห่ง
- Floor plan / E-Map เป็น P2 — ไม่บล็อก PPE core
