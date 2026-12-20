# AI Studio — Dataset Detail — `ai-studio-dataset-detail`

**อัปเดต:** 2026-12-20  
**Product Hub:** ยังไม่มี SCREENS entry (list มี `ai-studio-datasets`) · Snapshot: optional  
**Route:** `/app/ai-studio/datasets/:id` · **Priority:** P2

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `ai-studio-dataset-detail` |
| **Layout shell** | `AiStudioLayoutComponent` |
| **Component** | `datasets/dataset-detail.component.ts` |
| **Dialogs** | upload, zip upload, training create, confirm delete |
| **Guard** | `aiStudioFeatureGuard` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

จัดการ dataset เดี่ยว — สถิติ labeling, gallery, upload, auto-label, สร้าง training job, versions

**Training path:** หลังสร้าง dataset จาก list → เข้ามา upload + annotate

---

## 3. โครงสร้าง UI

```
back link → datasets list
header: name, badges, actions (upload, zip, delete, start training)
KPI grid + class distribution chart (echarts)
snapshot list + create snapshot + restore snapshot
gallery previews load through the authenticated image file endpoint
auto-label panel (model select + confidence)
gallery:
  filter toggle all/labeled/unlabeled
  search
  image grid → click → annotate route
recent training jobs (5)
file drop zone (bulk upload)
```

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Upload images | dialog / drop | POST `datasets/{id}/images` |
| Zip upload | dialog | POST extract endpoint; reindexes `dataset_images` so annotate can open |
| Gallery item | click | `/datasets/:id/annotate/:imageIndex` |
| Create snapshot | button | POST `datasets/{id}/versions` copies the working tree to `versions/v_<ts>/` |
| Restore snapshot | button + confirm | POST `datasets/{id}/versions/{version_id}/restore` saves the current working copy as `pre_restore`, then copies that version back and reindexes the gallery |
| Auto-label | run | POST auto-label job |
| Start training | dialog | POST `/train` with `dataset_version_id` and class names |
| Delete dataset | confirm | DELETE dataset → list |

---

## 5. User flows

### Happy path

1. Dataset list → เปิด dataset
2. Upload รูป PPE
3. Annotate บางส่วน + auto-label ที่เหลือ
4. Start training → ไป training detail

### Edge cases

| กรณี | พฤติกรรมที่คาดหวัง |
|------|-------------------|
| 0 images | empty gallery + hint upload |
| Delete ขณะ training active | confirm / backend 400 |

---

## 6. ฟอร์ม / Validation

Auto-label confidence default 0.35; model select required

---

## 7. API / Services

| การกระทำ | Endpoint | Service |
|----------|----------|---------|
| Detail | GET `/ai-studio/datasets/{id}` | `AIStudioService.getDataset` |
| Stats | GET `.../stats` | `getDatasetStats` |
| Versions | GET `.../versions` | `getDatasetVersions` |
| Snapshot | POST `.../versions` | `createDatasetVersion` |
| Restore | POST `.../versions/{version_id}/restore` | `restoreDatasetVersion` |
| Classes | GET/PUT `.../classes` | `getDatasetClasses` / `updateDatasetClasses` |
| Image file | GET `/ai-studio/dataset-images/{imageId}/file` | authenticated blob preview |
| Upload | POST `.../images` | multipart |
| Auto-label | POST auto-label | `startAutoLabel` |
| Training list | GET `/train` | filter by dataset_id |

---

## 8. Guards / Redirects

| เงื่อนไข | ปลายทาง |
|----------|---------|
| invalid id | error toast / back |

---

## 9. Feature flags

AI Studio feature guard

---

## 10. i18n

| Prefix | ตัวอย่าง key |
|--------|-------------|
| `AI_STUDIO.*` | dataset labels, upload, auto-label |

---

## 11. Responsive

gallery grid ปรับ columns; chart ย่อบน mobile

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `ai-studio-dataset-detail.png` | ~1184×814 (#main-content) | — |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| ครอบคลุม user journey ที่กำหนด | ☐ | training prep |
| UX ชัด / ภาษาไทยครบ key หลัก | ☐ | |
| ใช้งานได้ end-to-end | ☑ | คืนค่าสแนปช็อต Phase1 Loop แล้วรีเฟรช แกลเลอรียังมี 8 รูป และมีสแนปช็อต `pre_restore` |
| Mobile layout ไม่แตก | ☐ | |
| ไม่มี error ใน console ขณะใช้งานปกติ | ☐ | |

---

## 14. Known gaps / backlog

- แยก route id จาก list spec — Hub อาจใช้ id เดียว + note
- CVAT integration out of scope (in-browser annotate only)
