# IVAP Product Hub — ภาพรวมระบบ (HTML)

ศูนย์รวม **Overview · Architecture · Tech Stack · ฟีเจอร์หลัก · หน้าจอ (Snapshots)** สำหรับเปิดดูในเบราว์เซอร์

## เปิดใช้งาน

ดับเบิลคลิกหรือเปิดผ่าน HTTP:

```
docs/product-hub/ivap-product-overview.html
```

จาก repo root:

```powershell
python -m http.server 8766 --directory docs/product-hub
# http://localhost:8766/ivap-product-overview.html
```

> แนะนำใช้ local server เพื่อโหลดภาพ `screenshots/` และ Mermaid diagram ได้สม่ำเสมอ

## ใส่ Snapshot หน้าจอ

1. รันแอป (Docker หรือ `ng serve` + API)
2. Login tenant / superadmin ตาม [AGENTS.md](../../AGENTS.md)
3. ถ่ายภาพแต่ละ route → บันทึกเป็น `screenshots/{id}.png`
4. รายการ `id` และ URL: [screenshots/README.md](./screenshots/README.md)
5. รีเฟรช Product Hub — ภาพจะแทน placeholder อัตโนมัติ

## ไฟล์ที่เกี่ยวข้อง

| ไฟล์ | คำอธิบาย |
|------|----------|
| `ivap-product-overview.html` | หน้าหลัก |
| `screenshots/` | ภาพหน้าจอ (ไม่บังคับ commit) |

## ลิงก์อื่น

- [Plan Kanban](../plan-hub/ivap-plan-kanban.html) — ติดตามงาน go-live
- [One-pager PDF](../one-pager/ivap-platform-one-pager.html) — หน้าเดียว A4
- [ดัชนี docs](../README.md)
