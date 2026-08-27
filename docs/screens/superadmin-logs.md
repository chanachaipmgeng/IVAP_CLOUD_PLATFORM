# Superadmin — System Logs — `superadmin-logs`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`superadmin-logs`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/superadmin-logs.png`  
**Route:** `/superadmin/logs` · **Priority:** **P1**

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `superadmin-logs` |
| **Role** | `superadmin` |
| **Layout shell** | `SuperadminOpsLayoutComponent` + `app-superadmin-ops-nav` |
| **Component** | `features/superadmin/system-logs/system-logs.component.ts` |
| **Guard** | `authGuard` + `superadminGuard` |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

แดชบอร์ดสุขภาพแพลตฟอร์ม — API, PostgreSQL, Redis, GPU, Prometheus metrics ในหน้าเดียว

**Ops:** ตรวจก่อน go-live / incident — ไม่ใช่ log tail แบบ journald

---

## 3. โครงสร้าง UI

```
page header (TITLE + SUBTITLE) + Refresh button
grid 1/2/3 col:
  service cards ×5 (api, database, redis, gpu, metrics)
    icon tile + status dot (green/orange/red pulse)
last checked timestamp (center)
```

| Section | องค์ประกอบ | หมายเหตุ |
|---------|------------|----------|
| Header | `SYSTEM_LOGS.TITLE` | M3 stroked refresh |
| Cards | `ivap-panel` | status: online / offline / checking |

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Refresh | click | เรียก health + metrics ใหม่ |
| ngOnInit | auto | refresh ครั้งแรก |

---

## 5. User flows

### Happy path

1. Superadmin → Operations → System logs
2. ดู card ทั้ง 5 — ส่วนใหญ่ online (เขียว)
3. GPU offline ได้ถ้าไม่มี CUDA worker

### Edge cases

| กรณี | พฤติกรรมที่คาดหวัง |
|------|-------------------|
| `/health/detailed` fail | API + DB + Redis + GPU = offline/unknown |
| `/metrics` fail | metrics card offline |
| ไม่มี GPU | gpu card offline, status text จาก response |

---

## 6. ฟอร์ม / Validation

*(ไม่มีฟอร์ม)*

---

## 7. API / Services

| การกระทำ | Method | Endpoint | หมายเหตุ |
|----------|--------|----------|----------|
| Detailed health | GET | `{staticUrl}/health/detailed` | proxy ไป API |
| Metrics scrape | GET | `{staticUrl}/metrics` | responseType text, นับ series lines |

`environment.staticUrl` — มักเป็น origin เดียวกับ frontend (proxy dev)

---

## 8. Guards / Redirects

| เงื่อนไข | ปลายทาง |
|----------|---------|
| ไม่ login | `/login` |
| ไม่ใช่ superadmin | forbidden / redirect |

---

## 9. Feature flags

*(ไม่มี — หน้า ops คงที่)*

---

## 10. i18n

| Prefix | ตัวอย่าง key |
|--------|-------------|
| `SYSTEM_LOGS.*` | `TITLE`, `SVC_API`, `GPU_DEVICES`, `METRIC_SERIES`, `LAST_CHECKED` |

---

## 11. Responsive

| Breakpoint | พฤติกรรม |
|------------|----------|
| Desktop | grid 3 col |
| Tablet | grid 2 col |
| Mobile | stack 1 col; refresh ใต้ title |

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `superadmin-logs.png` | ~1184×814 (#main-content) | ops rail + 5 cards |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| ครอบคลุม user journey ที่กำหนด | ☐ | ops health smoke |
| UX ชัด / ภาษาไทยครบ key หลัก | ☐ | |
| ใช้งานได้ end-to-end | ☐ | ต้อง API + Redis + DB up |
| Mobile layout ไม่แตก | ☐ | |
| ไม่มี error ใน console ขณะใช้งานปกติ | ☐ | |

---

## 14. Known gaps / backlog

- ยังไม่มีใน Product Hub `SCREENS` + snapshot
- ไม่แสดง log lines จริง — ชื่อ "System logs" แต่เป็น health dashboard
- Observability (`/superadmin/observability`) ครอบคลุม Redis queue ลึกกว่า
