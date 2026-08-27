# AI Studio — Datasets — `ai-studio-datasets`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`ai-studio-datasets`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/ai-studio-datasets.png`  
**Route:** `/app/ai-studio/datasets` · **Priority:** **P2**

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `ai-studio-datasets` |
| **Guard** | `aiStudioFeatureGuard` |
| **Layout** | `AiStudioLayoutComponent` |
| **List** | `dataset-list.component.ts` |
| **Detail** | `dataset-detail.component.ts` → `/datasets/:id` |
| **Annotate** | `annotation-editor.component.ts` → `/datasets/:id/annotate/:imageIndex` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

จัดการชุดข้อมูลเทรน — สร้าง, อัปโหลดภาพ/ZIP, label bbox, เตรียมก่อน training

**PPE fine-tune:** เก็บภาพ violation จาก events/playback → annotate → training

---

## 3. โครงสร้าง UI

### List (`/datasets`)

```
section header + create button
filters: search, status (all/ready/uploading/other), category
view toggle cards | table
KPI: total, ready, images, training jobs
card/table row: name, category, image count, status badge, actions
drag-drop upload บน card (highlight)
dialogs: create, upload, zip upload, start training
```

### Detail (`/datasets/:id`)

```
back link, KPI health stats, version chart (ECharts)
gallery (all/labeled/unlabeled), drop upload
auto-label, start training, delete images
```

### Annotate (`/datasets/:id/annotate/:imageIndex`)

```
canvas bbox editor — YOLO format labels per image
prev/next image navigation
```

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Create dataset | dialog | POST dataset |
| Upload / ZIP | dialog หรือ drop | `uploadFilesToDataset` |
| Open detail | row click | navigate `:id` |
| Annotate | gallery | `/annotate/:index` |
| Start training | dialog | → training job |
| Delete dataset | confirm | remove |

---

## 5. User flows

1. Datasets → Create «PPE Site A»
2. Drop 50 ภาพ → status ready
3. Annotate แต่ละภาพ bbox helmet/vest
4. Start training → [ai-studio-training.md](./ai-studio-training.md)

---

## 6. ฟอร์ม / Validation

Create: name, category; upload ตรวจ file type ผ่าน `allowDatasetFileDrop`

---

## 7. API / Services

| การกระทำ | Service |
|----------|---------|
| CRUD datasets / images | `AIStudioService` |
| Stats / versions | dataset detail endpoints |
| Annotations save | annotation editor API |

---

## 8. Guards / Redirects

AI Studio guard; invalid `:id` → error state

---

## 9. Feature flags

AI Studio hub flag

---

## 10. i18n

Prefix `AI_STUDIO.DATASETS_*`, `AI_STUDIO.*`

---

## 11. Responsive

Cards/table toggle; annotation editor fullscreen-friendly

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `ai-studio-datasets.png` | ~1184×814 (#main-content) | list; detail/annotate optional |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Create + upload | ☐ | |
| Drag-drop on card | ☑ | |
| Annotate save | ☐ | |
| Start training link | ☑ | |

---

## 14. Known gaps / backlog

- Dataset detail ไม่มี id แยกใน Product Hub — อ้างอิงภายใต้ datasets
- `ai-studio-dataset-detail` ใน audit §I.3 ยังไม่มี spec แยก (รวมในที่นี่)
