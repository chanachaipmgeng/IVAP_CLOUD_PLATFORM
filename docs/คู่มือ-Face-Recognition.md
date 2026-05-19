# คู่มือ Face Recognition — การตั้งค่าและใช้งานจริง

เอกสารนี้ครอบคลุมการตั้งค่าระบบจดจำใบหน้าตั้งแต่ลงทะเบียน ตั้ง pipeline ดูผลลัพธ์ และตั้งค่าการแจ้งเตือน

---

## 1. ภาพรวมการทำงาน

```
ลงทะเบียนใบหน้า → สร้าง Pipeline → Worker ตรวจจับ → จับคู่ pgvector → Event → แจ้งเตือน
     (API)          (UI/API)        (InsightFace)    (face_matcher)    (Redis→DB)  (LINE/TG/Discord)
```

1. **ลงทะเบียน** — อัปโหลดรูปหน้าตรง → API สร้าง embedding 512 มิติ → เก็บใน `users.face_embedding`
2. **Pipeline** — จับคู่กล้อง + โมเดล InsightFace + ตั้งค่า `ai_config`
3. **Inference** — Worker อ่านสตรีม → ตรวจจับใบหน้า → ค้นหาใน DB ด้วย pgvector cosine distance
4. **Event** — ตรวจพบ → บันทึก snapshot/clip → publish ไป Redis → API persist ลง DB + แจ้งเตือน
5. **UI** — Face Monitor แสดงสตรีมสด + event log แบบ real-time; หน้า **Events** โหมด **Face recognition** + คอลัมน์สรุปชื่อที่ match / Unknown

---

## 2. ขั้นตอนลงทะเบียนใบหน้า (Face Enrollment)

### Best Practices สำหรับรูปภาพ
- ใช้รูป **หน้าตรง** ชัดเจน ไม่เอียง
- **แสงดี** — หลีกเลี่ยงย้อนแสง เงามืด
- **ใบหน้าเดียว** ในรูป — ระบบใช้ใบหน้าแรกที่ตรวจพบ
- ขนาดใบหน้าอย่างน้อย **80x80 พิกเซล**
- รองรับ JPEG, PNG, WebP (ไม่เกิน 10MB)

### วิธีลงทะเบียน

1. ไปที่ **Users** → คลิกไอคอน **Face** ที่ user ต้องการ
2. เลือกวิธี:
   - **อัปโหลดรูปภาพ** — เลือกไฟล์จากคอมพิวเตอร์
   - **ถ่ายผ่านเว็บแคม** — มี guide frame สำหรับจัดตำแหน่งใบหน้า
3. กด **ลงทะเบียน** — ระบบจะ:
   - ตรวจจับใบหน้าในรูป
   - สร้าง embedding 512 มิติ (InsightFace buffalo_l)
   - เก็บลงฐานข้อมูล
4. สถานะ **Enrolled** จะแสดงในตาราง

### ลงทะเบียนผ่าน API

```bash
curl -X POST "http://localhost:8000/api/v1/users/{user_id}/face/enroll" \
  -H "Authorization: Bearer <TOKEN>" \
  -F "file=@photo.jpg"
```

### ยกเลิกการลงทะเบียน (ล้าง embedding)

- **API:** `DELETE /api/v1/users/{user_id}/face` (สิทธิ์ admin+) — ตั้ง `users.face_embedding` เป็น NULL
- **UI:** หน้า **Users** — ปุ่มล้าง/รีเซ็ตใบหน้าเมื่อผู้ใช้มีสถานะ enrolled
- **Superadmin:** จาก **Superadmin → Companies** ใช้เมนูไป **`/app/users?company_id=<uuid>`** แล้วจัดการผู้ใช้ของ tenant นั้นได้เหมือน company admin (รวมลงทะเบียนและล้าง embedding)

---

## 3. ตั้งค่า Pipeline สำหรับ Face Recognition

### สร้าง Pipeline

1. ไปที่ **Pipelines** → **Add Pipeline**
2. เลือก **Camera** ที่ต้องการ
3. เลือก **AI Model** ที่เป็นประเภท `insightface` หรือ `face_recognition`
4. ตั้งค่า **Confidence / Target FPS** ในฟอร์ม และขยายแผง **Face & event alerting** เพื่อตั้ง `face_alert_mode`, `event_threshold`, `face_threshold`, `event_cooldown_seconds` — ค่าอื่นใน `ai_config` (เช่น `models[]`) จะถูกเก็บเมื่อบันทึก

หรือแก้ **AI Config** เป็น JSON โดยตรง (ตัวอย่าง):

```json
{
  "face_threshold": 0.6,
  "face_alert_mode": "all",
  "ai_fps": 5,
  "target_fps": 15,
  "event_cooldown_seconds": 30,
  "event_threshold": 0.5
}
```

### คำอธิบายค่า

| ค่า | ความหมาย | ค่าเริ่มต้น | แนะนำ |
|-----|----------|------------|-------|
| `face_threshold` | ค่า similarity ขั้นต่ำสำหรับจับคู่ | 0.6 | 0.5 (ทดสอบ) → 0.65 (production) |
| `face_alert_mode` | `all` / `unknown_only` / `known_only` — ควบคุมว่าเมื่อไรจะสร้าง event สำหรับใบหน้า | `all` | ใช้ `unknown_only` ลดสแปมจากคนรู้จัก |
| `ai_fps` | FPS สำหรับรัน AI inference | 5 | 3-5 (ประหยัด GPU) |
| `target_fps` | FPS สำหรับสตรีมวิดีโอ | 15 | 10-15 |
| `event_cooldown_seconds` | หน่วงเวลาก่อนส่ง event ซ้ำ (ต่อคน) | 30 | 30-60 |
| `event_threshold` | confidence ขั้นต่ำสำหรับสร้าง event | 0.5 | 0.4-0.6 |

### เริ่ม Pipeline

1. กด **Start** ที่ pipeline
2. Worker จะเชื่อมต่อกล้องและเริ่มประมวลผล

---

## 4. ดูผลลัพธ์

### Face Monitor (`/app/face-monitor`)
- เลือก Pipeline ที่รัน face recognition
- ดูสตรีมสดพร้อมกรอบ:
  - **เขียว** = คนที่รู้จัก (matched)
  - **แดง** = คนแปลกหน้า (unknown)
- Event Log ด้านขวาแสดง detection แบบ real-time

### Events (`/app/events`)
- สลับโหมด **Face recognition** — เรียก `GET /api/v1/events/faces` (กรอง pipeline / status ได้)
- คอลัมน์ **Face matches** สรุปชื่อจาก `payload.detections` (ไม่มีชื่อ = Unknown)
- ดู snapshot, confidence; จัดการสถานะ: pending → handled / dismissed

### Dashboard
- สถิติรวม: total events, pending, cameras, pipelines
- การ์ดสรุป **face events 24 ชั่วโมง** (`GET /events/faces` + `start_date`)
- กราฟ events-by-day, events-by-type

---

## 5. ตั้งค่าการแจ้งเตือน

### ไปที่ Settings → Notifications

เปิด **Notification Enabled** แล้วตั้งค่าช่องทาง:

### LINE Notify
1. สร้าง token ที่ https://notify-bot.line.me/
2. ใส่ token ในช่อง **LINE Notify Token**
3. ระบบจะส่งข้อความ + รูป snapshot เมื่อตรวจพบ

### Telegram
1. สร้าง bot ผ่าน @BotFather → ได้ `bot_token`
2. เพิ่ม bot เข้ากลุ่ม/แชท → หา `chat_id`
3. ตั้งค่าใน `notification_channels` (JSONB):
```json
{
  "telegram": {
    "bot_token": "123456:ABC...",
    "chat_id": "-100123456789"
  }
}
```
4. ระบบจะส่ง **รูป snapshot + ข้อความ** เมื่อตรวจพบ

### Discord
1. สร้าง webhook ใน Discord channel settings
2. ตั้งค่าใน `notification_channels`:
```json
{
  "discord_webhook_url": "https://discord.com/api/webhooks/..."
}
```
3. ระบบจะส่ง embed พร้อมรูป snapshot

### Webhook (Generic)
- ใส่ URL ในช่อง **Webhook URL**
- ระบบจะ POST JSON payload รวม matched_names + snapshot_url

---

## 6. การปรับแต่ง Threshold

### เมื่อ False Positive สูง (จับคู่ผิดคน)
- **เพิ่ม** `face_threshold` → 0.65, 0.7
- ตรวจสอบคุณภาพรูป enrollment

### เมื่อ False Negative สูง (ไม่จับคู่ทั้งที่เป็นคนเดียวกัน)
- **ลด** `face_threshold` → 0.5, 0.45
- ลงทะเบียนรูปใหม่ที่ชัดกว่า
- ตรวจมุมกล้องว่าใกล้เคียงกับรูป enrollment

### เมื่อ Event ท่วม
- **เพิ่ม** `event_cooldown_seconds` → 60, 120
- **เพิ่ม** `event_threshold` → 0.6

---

## 7. Production Checklist

- [ ] InsightFace model `buffalo_l` ดาวน์โหลดแล้วใน worker container
- [ ] API container มี InsightFace สำหรับ enrollment (หรือ enroll ผ่าน worker)
- [ ] Worker เข้าถึง RTSP stream ของกล้องได้
- [ ] `DATABASE_URL` ใน worker ชี้ PostgreSQL ถูกต้อง
- [ ] GPU memory เพียงพอ (~500MB ต่อ pipeline)
- [ ] Notification ตั้งค่าและทดสอบแล้ว
- [ ] `face_threshold` ปรับเหมาะกับสภาพแสง/กล้อง
- [ ] `event_cooldown_seconds` ตั้งค่าป้องกัน event ท่วม
- [ ] `PUBLIC_BASE_URL` env var ตั้งค่าให้ snapshot URL เข้าถึงได้จากภายนอก

---

## 8. Troubleshooting

| อาการ | แนวทาง |
|--------|--------|
| ลงทะเบียนไม่ได้ (No face detected) | ใช้รูปหน้าตรง ชัด มี 1 หน้า |
| จับคู่เป็น Unknown ตลอด | ตรวจ `company_id` ตรงกัน, ลด threshold, ตรวจรูป enrollment |
| Event ท่วม | เพิ่ม `event_cooldown_seconds` |
| Face Monitor ว่าง | ตรวจว่า pipeline ใช้โมเดลประเภท face |
| แจ้งเตือนไม่มีรูป | ตั้ง `PUBLIC_BASE_URL` ให้ถูกต้อง |
| GPU ไม่พอ | ลด `ai_fps`, ลด pipeline ที่รัน |

---

เอกสารที่เกี่ยวข้อง: [สถาปัตยกรรมระบบ.md](./สถาปัตยกรรมระบบ.md) · [คู่มือผู้ดูแลระบบ.md](./คู่มือผู้ดูแลระบบ.md) · [การแก้ปัญหาเบื้องต้น.md](./การแก้ปัญหาเบื้องต้น.md)
