# AI Studio — Annotation Editor — `ai-studio-annotation-editor`

**อัปเดต:** 2026-12-20  
**Product Hub:** ยังไม่มี SCREENS entry · Snapshot: optional  
**Route:** `/app/ai-studio/datasets/:id/annotate/:imageIndex` · **Priority:** P2

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `ai-studio-annotation-editor` |
| **Layout shell** | `AiStudioLayoutComponent` (full-width editor) |
| **Component** | `datasets/annotation-editor.component.ts` |
| **Guard** | `aiStudioFeatureGuard` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

วาด/แก้ bbox annotation ใน browser — class picker, save เป็น YOLO format ผ่าน backend

Phase 2.1 — lightweight แทน CVAT สำหรับ dataset เล็ก

---

## 3. โครงสร้าง UI

```
toolbar: back to dataset | prev/next image | save
canvas (#drawCanvas): draw / move / delete bbox
sidebar:
  class select + add class
  box list (select, delete)
image counter (index / total)
```

Pointer events บน canvas — normalized coords 0–1

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Draw drag | pointer | new EditorBox |
| Select box | click | highlight |
| Delete | key/button | remove box |
| Save | click | PATCH annotations |
| Prev/Next | nav | เปลี่ยน imageIndex route |
| Add class | input | PUT `/datasets/{id}/classes` writes `names` and `nc` to the working `data.yaml` |

---

## 5. User flows

1. Dataset detail → คลิกรูปที่ยังไม่ label
2. เลือก class "helmet" → ลาก bbox
3. Save → backend mirror `.txt` YOLO labels
4. Next image ต่อเนื่อง

### Edge cases

| กรณี | พฤติกรรมที่คาดหวัง |
|------|-------------------|
| imageIndex เกิน | clamp / redirect |
| save fail | toast error, คง state |

---

## 6. ฟอร์ม / Validation

bbox ต้องอยู่ใน canvas bounds; classId จาก dropdown

---

## 7. API / Services

| การกระทำ | Method | Endpoint |
|----------|--------|----------|
| Load dataset | GET | `/api/v1/ai-studio/datasets/{id}` |
| Load classes | GET | `/api/v1/ai-studio/datasets/{id}/classes` |
| Save classes | PUT | `/api/v1/ai-studio/datasets/{id}/classes` |
| Image bytes | GET | `/api/v1/ai-studio/dataset-images/{imageId}/file` |
| Save annotations | PATCH | `/api/v1/ai-studio/dataset-images/{imageId}/annotations` |

The editor loads the image as an authenticated blob. Class names come from the working copy `data.yaml`, not from an in-memory list only.

Body: bbox array normalized — backend writes YOLO `.txt`

---

## 8. Guards / Redirects

| เงื่อนไข | ปลายทาง |
|----------|---------|
| unsaved (future) | — ยังไม่มี guard |

---

## 9. Feature flags

AI Studio guard

---

## 10. i18n

| Prefix | ตัวอย่าง key |
|--------|-------------|
| `AI_STUDIO.*` | annotate, save, class labels |

---

## 11. Responsive

canvas scale ตาม container; toolbar wrap mobile

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `ai-studio-annotation-editor.png` | ~1184×814 (#main-content) | — |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| ครอบคลุม user journey ที่กำหนด | ☐ | |
| UX ชัด / ภาษาไทยครบ key หลัก | ☐ | |
| ใช้งานได้ end-to-end | ☐ | |
| Mobile layout ไม่แตก | ☐ | touch draw |
| ไม่มี error ใน console ขณะใช้งานปกติ | ☐ | |

---

## 14. Known gaps / backlog

- Heavy editing → CVAT phase 5+ (comment ใน source)
- ไม่มี polygon/segmentation — bbox only
