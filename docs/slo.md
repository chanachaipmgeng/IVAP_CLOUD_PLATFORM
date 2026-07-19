# Service Level Objectives (SLO) — IVAP

> กำหนดครั้งแรก: 17 ก.ค. 2026 · รีวิวทุกไตรมาส · alert อิง error-budget burn rate
> (multiwindow ตาม Google SRE Workbook) — rules อยู่ใน `prometheus/alert.rules.yml`
> กลุ่ม `ivap-slo-recording` + `ivap-slo-burn-rate`

## SLO ที่ประกาศ

| # | SLO | เป้าหมาย | หน้าต่างวัด | Error budget | วัดจาก |
|---|---|---|---|---|---|
| 1 | **API availability** — สัดส่วน request ที่ไม่เป็น 5xx | **99.9%** | 30 วัน | 0.1% (~43 นาที/เดือน) | `http_requests_total` |
| 2 | **API latency** — request ที่เสร็จภายใน 500ms | **95%** | 30 วัน | 5% | `http_request_duration_seconds_bucket{le="0.5"}` |
| 3 | **Pipeline uptime** — inference worker ทำงาน + มี pipeline active ตามคาด | best-effort (alert-based) | — | — | `up{job="inference-worker"}`, `ai_vision_pipelines_active` |

ยังไม่ประกาศ SLO แบบตัวเลขสำหรับ event end-to-end latency — ต้องเพิ่ม metric
เวลา "กล้องเห็นเหตุการณ์ → event ถึงหน้าจอ" ในฝั่ง worker ก่อน (backlog P1)

## Dashboard

Grafana → folder **IVAP** → **IVAP — SLO** (provision จาก
`monitoring/grafana/dashboards/slo.json`): availability + error budget
คงเหลือ 30 วัน, burn-rate 3 หน้าต่างพร้อมเส้น 1x/6x/14.4x, latency SLO,
และแถว pipeline reliability (auto-resume, per-pipeline FPS/frames)

> ⚠️ บทเรียน 2026-07-19: metric จริงของ instrumentator ใช้ label
> `status="5xx"` (ไม่ใช่ `status_code=~"5.."`) — alert `ApiHighErrorRate`
> เดิมจึงไม่เคย match อะไรเลย แก้แล้วทั้ง rules และ dashboards; เวลาเพิ่ม
> rule ใหม่ให้ validate expr กับ Prometheus จริงเสมอ (curl /api/v1/query)

## นโยบาย Alert (burn rate)

Burn rate = อัตราการใช้ error budget เทียบกับอัตราที่ "พอดีหมดเดือน" (1x)

| Alert | เงื่อนไข | ความหมาย | Severity / การตอบสนอง |
|---|---|---|---|
| `ApiAvailabilityFastBurn` | burn > 14.4x ทั้งหน้าต่าง 1h และ 5m | budget เดือนหมดใน ~2 วัน | **critical — page ทันที** |
| `ApiAvailabilitySlowBurn` | burn > 6x ทั้ง 6h และ 1h | budget หมดใน ~5 วัน | warning — ดูภายในชั่วโมงทำงาน |
| `ApiAvailabilityBudgetBurn3d` | อัตรา error 3 วัน > budget | รั่วช้า ๆ | info — เปิด ticket |
| `ApiLatencySloBurn` | ช้ากว่า 500ms เกิน 10% ทั้ง 6h และ 1h | latency SLO กำลังพัง | warning |

หลักการใช้:
- **Error budget เหลือ = ship feature ได้** / **budget หมด = freeze แล้วลงทุนกับ reliability** — ตัดสินใจด้วยตัวเลข ไม่ใช่ความรู้สึก
- Alert ตาม threshold เดิม (`ApiHighErrorRate`, `ApiHighLatencyP99`) ยังอยู่เป็น safety net ระยะสั้น; ระยะยาวเมื่อ burn-rate alert พิสูจน์ตัวเองแล้ว ค่อยถอด threshold rules ที่ซ้ำซ้อน

## การปรับตัวเลข

- ปรับ SLO target: แก้ตัวคูณ budget ใน `alert.rules.yml` (เช่น 99.5% → 0.005) + ตารางนี้
- เพิ่ม SLO ใหม่: เพิ่ม recording rule (`slo:<name>:rate<window>`) ก่อน แล้วจึงเพิ่ม burn-rate alert 2 หน้าต่างเสมอ (กัน alert เด้งจาก spike สั้น ๆ)
- ทุกครั้งที่แก้ ให้รัน `promtool check rules prometheus/alert.rules.yml` (CI ยังไม่บังคับ — backlog)
