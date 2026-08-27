# Superadmin — Observability — `superadmin-observability`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`superadmin-observability`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/superadmin-observability.png`  
**Route:** `/superadmin/observability` · **Priority:** **P1**

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `superadmin-observability` |
| **Layout** | `SuperadminOpsLayoutComponent` (left ops rail) |
| **Component** | `observability.component.ts` (inline template) |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

NOC platform — คิว Redis inference/training, worker count, heartbeats, worker nodes, reload models

**PPE go-live:** ตรวจคิวไม่ค้างหลัง start pipeline

---

## 3. โครงสร้าง UI

```
title + subtitle
KPI cards: task_queue_length, worker_count
app-worker-model-reload-panel
table worker_heartbeats (key, payload preview)
table worker nodes (id, hostname, last_seen)
```

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Reload models panel | ปุ่ม | broadcast worker config reload |
| — | read-only metrics | ไม่มี drill-down queue item |

---

## 5. User flows

1. Ops → Observability
2. ดู queue length หลัง storm events
3. Reload models หลังอัปโหลด global weight

---

## 6. ฟอร์ม / Validation

ไม่มีฟอร์ม

---

## 7. API / Services

| การกระทำ | Endpoint / Service |
|----------|-------------------|
| Observability snapshot | GET `/api/v1/superadmin/observability` |
| Worker nodes | `EnterpriseService.listWorkerNodes(true)` |
| Model reload | `WorkerModelReloadPanelComponent` |

---

## 8. Guards / Redirects

Superadmin + ops layout child

---

## 9. Feature flags

—

---

## 10. i18n

Prefix `OBSERVABILITY.*`, `ENTERPRISE.WORKER_*`

---

## 11. Responsive

Cards stack; tables scroll

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `superadmin-observability.png` | ~1184×814 (#main-content) | — |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist (§I.2 #3)

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Queue + workers load | ☐ | Redis + worker |
| Heartbeats table | ☐ | |
| Model reload | ☐ | |

---

## 14. Known gaps / backlog

- ไม่ auto-refresh — โหลดครั้งเดียว onInit
- Training queue แยกจาก inference ใน backend — UI รวม task_queue เดียว
