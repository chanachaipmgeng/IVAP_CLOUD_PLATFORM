# Settings — Worker Inference — `settings-worker`

**อัปเดต:** 2026-06-16  
**Product Hub:** ยังไม่มี SCREENS entry · Snapshot: optional `settings-worker.png`  
**Route:** `/app/settings/worker` · **Priority:** P1

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `settings-worker` |
| **Layout shell** | `SettingsLayoutComponent` |
| **Component** | `settings-worker.component.ts` |
| **Child panel** | `WorkerModelReloadPanelComponent` (`surface` default) |
| **Guard** | `settingsPermissionGuard('models:write')` |

Nav: แสดงเมื่อ `canWorkerReload()` — permission `models:write`

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

ดู heartbeat AI worker และสั่ง reload model weights หลังอัปโหลด `.pt` ใหม่

**Ops:** หลัง promote model ใน AI Models — reload ให้ worker โหลด weights โดยไม่ restart container

---

## 3. โครงสร้าง UI

```
SettingsSectionHeader (WORKER_INFERENCE_TAB)
ivap-panel
  app-worker-model-reload-panel
    worker table (id, pipelines, previews, enroll, playground, rss, cpu, ts)
    Reload all / per-worker actions
    reload results table
```

*(Observability superadmin ใช้ panel เดียวกัน `surface="m3"`)*

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Refresh | click | `WorkerControlService.getStats` + `getReloadResults` |
| Reload | click worker / all | POST reload → poll results |
| ngOnInit | auto | refreshAll |

---

## 5. User flows

1. อัปโหลด model ใหม่ใน AI Models
2. Settings → Worker → ดู worker online
3. Reload → รอ result success → pipeline ใช้ weights ใหม่

### Edge cases

| กรณี | พฤติกรรมที่คาดหวัง |
|------|-------------------|
| ไม่มี worker | table ว่าง + error toast |
| Reload ขณะ busy | ปุ่ม disabled |

---

## 6. ฟอร์ม / Validation

*(ไม่มีฟอร์ม — action buttons)*

---

## 7. API / Services

| การกระทำ | Service |
|----------|---------|
| Worker stats | `WorkerControlService.getStats()` |
| Reload | `WorkerControlService.requestReload(...)` |
| Results | `WorkerControlService.getReloadResults()` |

Backend: worker control endpoints (Redis heartbeat)

---

## 8. Guards / Redirects

| เงื่อนไข | ปลายทาง |
|----------|---------|
| ไม่มี `models:write` | nav ซ่อน + guard |

---

## 9. Feature flags

*(ไม่มี)*

---

## 10. i18n

| Prefix | ตัวอย่าง key |
|--------|-------------|
| `SETTINGS.*` | `WORKER_INFERENCE_TAB` |
| `WORKER_RELOAD.*` | `ERR_STATS`, reload labels |

---

## 11. Responsive

Panel tables horizontal scroll บน mobile

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `settings-worker.png` | ~1184×814 (#main-content) | — |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| ครอบคลุม user journey ที่กำหนด | ☐ | หลัง upload model |
| UX ชัด / ภาษาไทยครบ key หลัก | ☐ | |
| ใช้งานได้ end-to-end | ☐ | ต้องมี GPU worker |
| Mobile layout ไม่แตก | ☐ | |
| ไม่มี error ใน console ขณะใช้งานปกติ | ☐ | |

---

## 14. Known gaps / backlog

- ยังไม่มี Hub id
- Training worker แยกจาก inference worker — panel เน้น inference heartbeat
