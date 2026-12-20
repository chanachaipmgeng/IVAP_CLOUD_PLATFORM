# AI Studio — Training Detail — `ai-studio-training-detail`

**อัปเดต:** 2026-12-20  
**Product Hub:** ยังไม่มี SCREENS entry (list มี `ai-studio-training`) · Snapshot: optional  
**Route:** `/app/ai-studio/training/:id` · **Priority:** P2

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `ai-studio-training-detail` |
| **Layout shell** | `AiStudioLayoutComponent` |
| **Component** | `training/training-detail.component.ts` |
| **Dialog** | Promote to AIModel (inline `TrainingDetailPromoteDialogComponent`) |
| **Guard** | `aiStudioFeatureGuard` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

ติดตาม training job แบบ real-time — progress, loss curve, live log, cancel/resume, promote weights เป็น AIModel

**PPE custom model:** หลัง train เสร็จ → promote → ใช้ใน pipeline

---

## 3. โครงสร้าง UI

```
header card: status badge, progress bar, dataset link, snapshot label, class list, base model, epochs
action buttons: cancel | resume | delete | promote | download artifacts
ECharts loss/mAP curve (จาก epoch events)
live log panel (WS stream + scroll)
poll fallback 10s GET /train/{id}
artifacts list / download links
```

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| WS | connect | `WS /ws/training-log/{job_id}` → append logs + chart |
| Cancel | click | POST cancel |
| Resume | click | POST resume (จาก checkpoint) |
| Promote | dialog | POST `/train/{id}/promote` → AIModel |
| Delete | confirm | DELETE job |
| Poll | interval 10s | sync status ถ้า WS drop |

---

## 5. User flows

### Happy path

1. สร้าง job จาก dataset detail
2. เปิด training detail — ดู log + curve
3. status `completed` → Promote → ตั้ง algorithm + version
4. ไป AI Models / Pipelines เลือก model ใหม่

### Edge cases

| กรณี | พฤติกรรมที่คาดหวัง |
|------|-------------------|
| CUDA OOM | status failed + log message |
| WS disconnect | poll ยังอัปเดต status |
| Cancel mid-epoch | status cancelled |

---

## 6. ฟอร์ม / Validation

Promote dialog: name, algorithmCode (promotable only), modelType, version

---

## 7. API / Services

| การกระทำ | Method | Endpoint |
|----------|--------|----------|
| Job detail | GET | `/api/v1/ai-studio/train/{id}` |
| Cancel | POST | `.../cancel` |
| Resume | POST | `.../resume` |
| Promote | POST | `.../promote` |
| Artifacts | GET | `.../artifacts`, download file |
| Live log | WS | `/ws/training-log/{id}` |

Services: `AIStudioService`, `WebSocketService`, `AlgorithmService`

---

## 8. Guards / Redirects

| เงื่อนไข | ปลายทาง |
|----------|---------|
| job ไม่พบ | toast + back list |

---

## 9. Feature flags

AI Studio guard; GPU training worker ต้องรัน

---

## 10. i18n

| Prefix | ตัวอย่าง key |
|--------|-------------|
| `AI_STUDIO.*` | `PROMOTE_TITLE`, `LOG_LINES`, status labels |

---

## 11. Responsive

log panel fixed height scroll; chart ย่อ mobile

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `ai-studio-training-detail.png` | ~1184×814 (#main-content) | — |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| ครอบคลุม user journey ที่กำหนด | ☐ | custom PPE model |
| UX ชัด / ภาษาไทยครบ key หลัก | ☐ | |
| ใช้งานได้ end-to-end | ☐ | ต้อง GPU worker |
| Mobile layout ไม่แตก | ☐ | |
| ไม่มี error ใน console ขณะใช้งานปกติ | ☐ | |

---

## 14. Known gaps / backlog

- mAP/loss ใน chart ขึ้นกับ worker emit `extra` — อาจว่างบาง job
- ดู skill `ai-studio-gpu-training` สำหรับ OOM/resume runbook
