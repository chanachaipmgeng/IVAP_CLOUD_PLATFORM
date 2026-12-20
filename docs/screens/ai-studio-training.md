# AI Studio — Training — `ai-studio-training`

**อัปเดต:** 2026-12-20  
**Product Hub:** [`ai-studio-training`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/ai-studio-training.png`  
**Route:** `/app/ai-studio/training` · **Priority:** **P2**

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `ai-studio-training` |
| **Guard** | `aiStudioFeatureGuard` |
| **List** | `training-list.component.ts` |
| **Detail** | `training-detail.component.ts` → `/training/:id` |
| **Dialogs** | create, delete, promote |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

สร้างและติดตามงานเทรน YOLO — metrics, log สด, resume จาก checkpoint, promote → AIModel

**PPE:** fine-tune หลัง annotate dataset → deploy weight ใหม่ใน [pipelines.md](./pipelines.md)

ดู skill: `.cursor/skills/ai-studio-gpu-training/SKILL.md` สำหรับ OOM/resume

---

## 3. โครงสร้าง UI

### List

```
section header + create job
filters: search, status (running/queued/completed/failed/cancelled)
KPI stats, cards/table
columns: base_model, dataset, status, progress bar, metrics short, timing, actions
poll every 5s when jobs active
actions: open detail, resume (last.pt), delete
```

### Detail (`/training/:id`)

```
header: status, progress, dataset link, epochs
WS live log `/ws/training-log/{id}`
ECharts loss/mAP curve
Promote to AIModel dialog (algorithm code, name)
poll GET job every 10s
cancel job
```

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Create | dialog | POST training job |
| Resume | list/detail | continue from last.pt |
| Promote | dialog | create AIModel + link algorithm |
| Delete | dialog | remove job + artifacts option |
| Cancel | detail | stop running job |

---

## 5. User flows

1. Training → Create — เลือก dataset, snapshot (ค่าเริ่มคือล่าสุด), ชื่อคลาส, base model + epochs
2. เปิด detail — ดู snapshot, class list, log + curve
3. Completed → Promote → เก็บ `class_list` แล้วใช้ใน ai-models / pipeline
4. Failed OOM → resume ตาม GPU skill

---

## 6. ฟอร์ม / Validation

Create dialog: dataset required, snapshot default latest, class names editable, base_model, hyperparams  
Promote: name + algorithm code (`isPromotableAlgorithmType`); class names are copied from the trained version

---

## 7. API / Services

| การกระทำ | Service |
|----------|---------|
| Jobs CRUD | `AIStudioService` |
| Training log WS | `WebSocketService` |
| Promote | AIStudio + AIModel |
| Algorithms list | `AlgorithmService` (promote dialog) |

---

## 8. Guards / Redirects

AI Studio guard; training worker แยกจาก inference worker

---

## 9. Feature flags

GPU training worker required

---

## 10. i18n

Prefix `AI_STUDIO.TRAINING_*`, `AI_STUDIO.PROMOTE_*`

---

## 11. Responsive

Log panel + chart stack mobile

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `ai-studio-training.png` | ~1184×814 (#main-content) | — |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Create job | ☐ | GPU |
| WS log | ☐ | |
| Resume | ☐ | |
| Promote → model | ☐ | |
| List poll 5s | ☑ | |

---

## 14. Known gaps / backlog

- Training detail ไม่มี Hub id แยก
- Drift alerts (`/drift-alerts`) — rollout แยก / P2 optional
