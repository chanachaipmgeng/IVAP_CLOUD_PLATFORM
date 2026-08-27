# Live — ศูนย์ดูสด — `live-overview` (ยุบรวมแล้ว)

**อัปเดต:** 2026-08-09

> **หน้านี้ถูกยุบรวมเข้า [Command Center](./command-center.md) (`/app/command-center/map`) แล้ว**
> Route เดิม `/app/live/overview` → `/app/command-center/map`; `/app/live` → `wall` → `/app/command-center/wall` (`live.routes.ts`)

ฟังก์ชันเดิมย้ายไปที่ใหม่ดังนี้:

| ฟังก์ชันเดิม (Live overview) | ที่ใหม่ |
|------------------------------|--------|
| Feed เหตุการณ์สด (WS + REST) + event detail dialog | Command Center Map — แผงแจ้งเตือน (severity filter + ปุ่ม info เปิด `EventDetailDialogComponent`) |
| แผนที่ floor plan ต่อ location + จุดกล้อง | Command Center Map — สลับมุมมองแผนที่ **Geo / แผนผังอาคาร** (จุดกล้อง: running → เปิด live, ไม่รัน → camera preview dialog) |
| Quick wall 2×2 | [Video wall](./live-wall.md) workspace `/app/command-center/wall` (legacy `/app/live/wall` redirect) |
| Pipelines ตามกล้อง + Open live | การ์ดกล้องสด (ขวา) ใน Command Center Map + หน้า [Pipelines](./pipelines.md) |
| Shortcut cards (wall / pipelines) | ลิงก์ด่วนในแผง System health (Events / Video wall / Playback / Pipelines) + แท็บ Map \| Wall ใน header |

Component `live-hub` ถูกลบออกจาก codebase แล้ว (2026-08) — i18n block `LIVE_HUB` ถูกถอดออกด้วย

---

## Screenshots (legacy id)

| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `live-overview.png` | ~1184×814 (#main-content) | Hub id เดิม — capture script ยังแคป route redirect `/app/live/overview` · UI จริงอยู่ที่ [Command Center](./command-center.md) |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)
