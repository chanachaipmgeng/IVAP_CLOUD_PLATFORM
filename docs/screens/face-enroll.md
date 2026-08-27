# ลงทะเบียนใบหน้า — `face-enroll`

**อัปเดต:** 2026-06-16  
**Product Hub:** [`face-enroll`](../product-hub/ivap-product-overview.html#screens) · Snapshot: `docs/product-hub/screenshots/face-enroll.png`  
**Route:** `/app/users/:id/face` · **Priority:** **P2**

---

## 1. Metadata

| ฟิลด์ | ค่า |
|-------|-----|
| **id** | `face-enroll` |
| **Role** | `tenant` |
| **Component หลัก** | `face-enrollment.component.ts` |
| **Alt entry** | `FaceEnrollDialogComponent` จาก [users.md](./users.md) |

---

## 2. วัตถุประสงค์ / ผู้ใช้เป้าหมาย

เก็บ face embedding (512-d) สำหรับ InsightFace — webcam หรืออัปโหลดภาพ

**PPE:** ไม่ใช้ — สำหรับ face recognition module

---

## 3. โครงสร้าง UI

```
back link (users)
mat-tabs: Webcam | Upload
Webcam: ngx-webcam capture + preview
Upload: file drop zone + file input
Upload button → POST face image
```

---

## 4. การโต้ตอบ (Interactions)

| องค์ประกอบ | การกระทำ | ผลลัพธ์ |
|------------|----------|---------|
| Capture | webcam trigger | JPEG blob → selectedFile |
| File select/drop | choose image | selectedFile |
| Upload | ปุ่ม | `UserService.uploadFace(userId, file)` |
| Response 202 | async queue | toast queued |
| Response 200 | sync | toast success |

Superadmin: `?company_id=` บน route (tenantGuard)

---

## 5. User flows

1. Users → menu → Face enrollment (full page)
2. Tab Webcam → capture → Upload
3. กลับ users — column face status อัปเดต

---

## 6. ฟอร์ม / Validation

ต้องมี file ก่อน upload; userId จาก route `:id`

---

## 7. API / Services

| การกระทำ | Endpoint | Service |
|----------|----------|---------|
| Upload face | POST user face | `UserService.uploadFace` |

Worker ประมวลผล embedding → `users.face_embedding`

---

## 8. Guards / Redirects

Tenant guard + company_id สำหรับ superadmin

---

## 9. Feature flags

ต้องเปิด face pipeline / module

---

## 10. i18n

Prefix `FACE_ENROLL.*`

---

## 11. Responsive

Single column card — ใช้ได้บนมือถือ (webcam permission)

---

## 12. Screenshots


| ไฟล์ | Viewport | หมายเหตุ |
|------|----------|----------|
| `face-enroll.png` | ~1184×814 (#main-content) | optional (ต้อง permission camera) |

**มาตรฐานแคป:** ดู [README.md](./README.md#มาตรฐาน-screenshot) · `..\..\scripts\capture-product-hub-screenshots.ps1 -Light` (จาก repo root)


---

## 13. Audit checklist

| หัวข้อ | ผ่าน | หมายเหตุ |
|--------|:----:|----------|
| Webcam capture | ☐ | HTTPS |
| File upload | ☑ | |
| Async 202 | ☐ | |
| company_id superadmin | ☑ | |

---

## 14. Known gaps / backlog

- Dialog variant ซ้ำ logic — ใช้ quick enroll จาก users list
- ไม่แสดง preview embedding / quality score
