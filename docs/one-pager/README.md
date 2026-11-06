# IVAP One-Pager (PDF)

ไฟล์ **`ivap-platform-one-pager.html`** ออกแบบให้พิมพ์ **หน้าเดียว A4** (พื้นหลังเข้ม + accent cyan/purple) สำหรับแจกในการนำเสนอ

**ทางเลือกที่อัปเดตกว่า:** [Product Hub](../product-hub/ivap-product-overview.html) — ~50 หน้าจอ + architecture + hover purpose/usage

## วิธีได้ไฟล์ PDF

### วิธีที่ 1 — เบราว์เซอร์ (แนะนำ)

1. เปิด `ivap-platform-one-pager.html` ใน Chrome หรือ Edge (ดับเบิลคลิกไฟล์ หรือลากเข้าเบราว์เซอร์)
2. กดปุ่ม **พิมพ์ / บันทึกเป็น PDF** บนหน้า หรือ `Ctrl+P`
3. ตั้งค่า:
   - **Destination:** Save as PDF
   - **Paper:** A4
   - **Margins:** Default หรือ None
   - เปิด **Background graphics** / พื้นหลัง (สำคัญ — ให้พื้นหลังสีเข้มและ accent แสดง)
4. บันทึกเป็น `IVAP-Platform-One-Pager.pdf`

### วิธีที่ 2 — PowerShell (Chrome/Edge headless)

ถ้ามี Chrome ติดตั้ง:

```powershell
$html = Resolve-Path "docs/one-pager/ivap-platform-one-pager.html"
$pdf  = Join-Path (Split-Path $html) "IVAP-Platform-One-Pager.pdf"
& "${env:ProgramFiles}\Google\Chrome\Application\chrome.exe" `
  --headless --disable-gpu --print-to-pdf="$pdf" "file:///$($html -replace '\\','/')"
```

หรือ Edge:

```powershell
& "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe" `
  --headless --disable-gpu --print-to-pdf="$pdf" "file:///$($html -replace '\\','/')"
```

## เนื้อหาที่เกี่ยวข้อง

- [product-hub/ivap-product-overview.html](../product-hub/ivap-product-overview.html) — ภาพรวม + snapshot หน้าจอ
- [เอกสารนำเสนอ-หลักการทำงาน.md](../เอกสารนำเสนอ-หลักการทำงาน.md) — ฉบับเต็ม + แผน 10 สไลด์
- [สถาปัตยกรรมระบบ.md](../สถาปัตยกรรมระบบ.md) — รายละเอียดเทคนิค
