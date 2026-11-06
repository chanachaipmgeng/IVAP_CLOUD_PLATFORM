# Media storage: S3-compatible object store (MinIO/AWS)

> แผนและเครื่องมือย้าย media จากดิสก์ (StaticFiles) ไปเก็บบน object store พร้อม
> **presigned URL** — จำเป็นเมื่อ scale API เป็นหลาย node (ดิสก์ต่อ node ไม่แชร์กัน)
>
> โค้ด: `app/services/media_storage.py` · สคริปต์: `scripts/migrate_media_to_s3.py`

## สถานะ

- ค่าเริ่มต้น `MEDIA_STORAGE_BACKEND=local` — พฤติกรรมเดิมทุกอย่าง (เก็บดิสก์ เสิร์ฟผ่าน
  StaticFiles/nginx) ไม่มีอะไรเปลี่ยน
- backend `s3` พร้อมใช้ (พิสูจน์กับ MinIO แล้ว: save → presigned URL → fetch → delete)
- **แยกจาก** ฟีเจอร์ `INTEGRATION_S3_*` (นั่นคือส่ง media ออกทาง webhook ปลายทาง ไม่ใช่
  ที่เก็บหลัก)

## สถาปัตยกรรม

`MediaStorage` เป็น seam กลาง (`get_media_storage()` เลือกตาม `MEDIA_STORAGE_BACKEND`):

| | local | s3 |
|---|---|---|
| `save(category, filename, data)` | เขียนลง dir ของ category | `put_object` ขึ้น bucket |
| `public_url(...)` | `/<prefix>/<name>` (StaticFiles) | **presigned GET URL** (หมดอายุตาม TTL) |
| `delete(...)` | `os.remove` | `delete_object` |

Object key = `<MEDIA_S3_PREFIX>/<category>/<filename>` (เช่น `media/clips/uuid.mp4`).
Category → dir/prefix map อยู่ใน `media_storage.CATEGORIES`.

## ตัวแปรตั้งค่า

| ตัวแปร | ค่าเริ่มต้น | หมายเหตุ |
|---|---|---|
| `MEDIA_STORAGE_BACKEND` | `local` | `local` \| `s3` |
| `MEDIA_S3_ENDPOINT` | (ว่าง) | MinIO/custom เช่น `http://minio:9000`; ว่าง = AWS |
| `MEDIA_S3_BUCKET` | (ว่าง) | เช่น `ivap-media` |
| `MEDIA_S3_PREFIX` | `media` | prefix ใน bucket |
| `MEDIA_S3_PRESIGN_TTL_SECONDS` | `3600` | อายุ presigned URL |
| `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` | (ว่าง) | credential ของ object store |

## MinIO สำหรับ dev/staging (opt-in)

```bash
MEDIA_S3_BUCKET=ivap-media docker compose --profile media-s3 up -d minio minio-init
# console: http://localhost:9001 (minioadmin / minioadmin)
```

## ขั้นตอนย้าย (phased, ไม่มี downtime)

1. **เตรียม**: ตั้ง bucket + credential; ยังคง `MEDIA_STORAGE_BACKEND=local`
2. **คัดลอกของเดิม** (ยังเสิร์ฟจาก local อยู่):
   ```bash
   docker compose exec api python -m scripts.migrate_media_to_s3            # dry-run ตรวจก่อน
   docker compose exec api python -m scripts.migrate_media_to_s3 --confirm  # อัปโหลดจริง
   ```
   สคริปต์ idempotent + ไม่ลบไฟล์ local
3. **สลับ**: ตั้ง `MEDIA_STORAGE_BACKEND=s3` แล้ว rollout — โค้ดที่เขียน media ใหม่ผ่าน
   `get_media_storage()` จะไปที่ S3 และคืน presigned URL
4. **ตามเก็บส่วนต่าง**: รัน migrate อีกรอบเพื่อคัดลอกไฟล์ที่เขียนช่วงสลับ
5. **เลิกใช้ดิสก์**: เมื่อยืนยันว่าเสิร์ฟจาก S3 ครบ ค่อยเลิก StaticFiles mount + ลด volume

> **Phase 2 (API + worker write sites):** company logo, user avatar, tenant
> sounds, floor plans, camera previews **และ** worker snapshots/clips เขียนผ่าน
> `get_media_storage().save(...)` (ดู `app/services/worker_media.py` /
> `worker/media_persist.py`) และเก็บ **stable path** `/prefix/filename` ใน DB —
> เรียก `resolve_media_url(...)` ตอนตอบ client เมื่อ backend เป็น `s3` (presigned).
> StaticFiles mount ยังจำเป็นตอน `local`. Model registry: [`model-registry.md`](./model-registry.md).

## ข้อควรระวัง

- ไฟล์ media เป็น **write-once uuid-suffixed** อยู่แล้ว — ไม่ทับกัน จึง cache ได้ยาว
- presigned URL หมดอายุ — frontend ต้องดึง URL ใหม่จาก API ไม่ hardcode/แคชข้าม TTL
- ตั้ง bucket ให้ **ไม่ public**; เข้าถึงผ่าน presigned เท่านั้น (ข้อมูลภาพบุคคล = PDPA)
