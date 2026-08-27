# IVAP Plan Hub — Kanban รวมแผนงาน

ศูนย์รวมแผน **SaaS PPE / Go-live** แบบ Kanban — ลากการ์ดเปลี่ยนสถานะ บันทึกใน `localStorage` ของเบราว์เซอร์

## เปิดใช้งาน

เปิดไฟล์ในเบราว์เซอร์ (ดับเบิลคลิกหรือ Live Server):

```
docs/plan-hub/ivap-plan-kanban.html
```

หรือจาก repo root:

```bash
# Python
python -m http.server 8765 --directory docs/plan-hub
# แล้วเปิด http://localhost:8765/ivap-plan-kanban.html
```

## ฟีเจอร์

- คอลัมน์ Kanban: **คิวงาน (Backlog)** · **จะทำ (Todo)** · **กำลังทำ** · **เสร็จแล้ว**
- กรองตาม **แทร็ก** (โค้ด / โมเดล / Go-live / เอกสาร / Backlog)
- กรอง **P0 / P1 / P2**
- ค้นหาข้อความ
- **เพิ่มการ์ด** + ลบการ์ด (การ์ดจากแผนเริ่มต้นลบไม่ได้ — ย้ายคอลัมน์ได้)
- **ส่งออก / นำเข้า JSON** — แชร์สถานะกับทีมหรือสำรอง
- ลิงก์ไปเอกสาร `.md` ใน `docs/`

## แหล่งข้อมูลเริ่มต้น

| แทร็ก | เอกสาร |
|--------|--------|
| งานค้างทั้งหมด | [สถานะงานที่เหลือ.md](../สถานะงานที่เหลือ.md) |
| โมเดล | [แนวทางเทรนโมเดล-SaaS-PPE.md](../แนวทางเทรนโมเดล-SaaS-PPE.md) |
| Go-live ops | [ops-go-live-checklist.md](../ops-go-live-checklist.md) |

## อัปเดตการ์ด

แก้ `docs/plan-hub/kanban-data.json` (อย่าแก้ `INITIAL_CARDS` ใน HTML) แล้ว bump `_version` = `Date.now()` · sync ตารางใน [สถานะงานที่เหลือ.md](../สถานะงานที่เหลือ.md)

## ดัชนีเอกสารทั้งหมด

[docs/README.md](../README.md)
