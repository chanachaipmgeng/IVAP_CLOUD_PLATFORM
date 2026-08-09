# Live — ศูนย์ดูสด — `live-overview` (ยุบรวมแล้ว)

**อัปเดต:** 2026-08-09

> **หน้านี้ถูกยุบรวมเข้า [Command Center](./command-center.md) (`/app/command-center`) แล้ว**
> Route เดิม `/app/live/overview` redirect ไป `/app/command-center` (`live.routes.ts`) และ `/app/live` redirect ไป `wall`

ฟังก์ชันเดิมย้ายไปที่ใหม่ดังนี้:

| ฟังก์ชันเดิม (Live overview) | ที่ใหม่ |
|------------------------------|--------|
| Feed เหตุการณ์สด (WS + REST) + event detail dialog | Command Center — แผงแจ้งเตือน (severity filter + ปุ่ม info เปิด `EventDetailDialogComponent`) |
| แผนที่ floor plan ต่อ location + จุดกล้อง | Command Center — สลับมุมมองแผนที่ **Geo / แผนผังอาคาร** (จุดกล้อง: running → เปิด live, ไม่รัน → camera preview dialog) |
| Quick wall 2×2 | ใช้ [Video wall](./live-wall.md) (`/app/live/wall`) — ลิงก์ด่วนจาก Command Center |
| Pipelines ตามกล้อง + Open live | การ์ดกล้องสด (ขวา) ใน Command Center + หน้า [Pipelines](./pipelines.md) |
| Shortcut cards (wall / pipelines) | ลิงก์ด่วนในแผง System health ของ Command Center (Events / Video wall / Playback / Pipelines) |

Component `live-hub` ถูกลบออกจาก codebase แล้ว (2026-08) — i18n block `LIVE_HUB` ถูกถอดออกด้วย
