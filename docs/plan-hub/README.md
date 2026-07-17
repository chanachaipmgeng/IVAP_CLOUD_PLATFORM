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
| โค้ด | [แผนปรับปรุงโค้ด-ก่อน-go-live-SaaS-PPE.md](../แผนปรับปรุงโค้ด-ก่อน-go-live-SaaS-PPE.md) |
| โมเดล | [แนวทางเทรนโมเดล-SaaS-PPE.md](../แนวทางเทรนโมเดล-SaaS-PPE.md) |
| Go-live | [checklist-ก่อนลูกค้าเจ้าแรก-SaaS-PPE.md](../checklist-ก่อนลูกค้าเจ้าแรก-SaaS-PPE.md) |
| Backlog | [gap_analysis.md](../../gap_analysis.md) |

## อัปเดตการ์ดเริ่มต้น

แก้ไขอาร์เรย์ `INITIAL_CARDS` ใน `ivap-plan-kanban.html` แล้วรีเฟรช (หรือนำเข้า JSON ที่ส่งออกแล้วแก้)

## ดัชนีเอกสารทั้งหมด

[docs/README.md](../README.md)
