# QA: Face detection / recognition (ครบวงจร)

ใช้เช็คลิสต์นี้หลัง deploy หรือ dev แบบ Docker เต็มสแตก (API + Worker + Postgres + Redis)

## 1. โครงสร้างบริการ

- [ ] `postgres` healthy, `redis` healthy
- [ ] `api` ตอบ `GET /health/detailed`
- [ ] `worker` รันอยู่ และ `backend/.env` มี **`DATABASE_URL`** เดียวกับที่ API ใช้ (worker โหลด `env_file` เดียวกัน)
- [ ] กล้อง `stream_url` เข้าถึงได้จาก **worker** (ไม่ใช่แค่เบราว์เซอร์)

## 2. ลงทะเบียนใบหน้า (Enrollment)

- [ ] ล็อกอิน `company_admin` ของบริษัทที่ทดสอบ
- [ ] **Users** → เปิด Face enroll (dialog หรือหน้า `/app/users/:id/face`) → อัปโหลด/แคปภาพหน้าตรง
- [ ] ตรวจว่า API `POST /users/{id}/face/enroll` สำเร็จ และรายการ user แสดงสถานะมีใบหน้าแล้ว

## 3. Pipeline

- [ ] สร้างหรือเลือก pipeline ที่โมเดลหลักหรือขั้น cascade เป็น **`insightface`** / **`face_recognition`** / **`face`**
- [ ] ตั้ง **`face_threshold`** ใน pipeline dialog (หรือพึ่งค่า default จาก Settings → AI Thresholds หลัง merge ที่ worker)
- [ ] **Start** pipeline จน `status` = running

## 4. การทำงานแบบเรียลไทม์

- [ ] เปิด **Face Monitor** (`/app/face-monitor`) → เลือก pipeline ที่รายการแสดงเป็น “ใบหน้า” (ถูกกรองแล้ว)
- [ ] มีสตรีมภาพ (หรือ error จากสตรีมชัดเจน) และเมื่อมีหน้าในเฟรม ควรมี event log (ทราบตัว / Unknown)
- [ ] **Events** → แท็บ **Face recognition** แสดงประวัติ `GET /events/faces`

## 5. Seed / Demo

- [ ] หลัง `seed_mockup` ควรมี pipeline face แบบ **running** อย่างน้อยหนึ่งเส้นต่อบริษัท และ event ตัวอย่าง `face_recognition` ในรายการ (สำหรับ UI ว่างไม่แห้ง)

## 6. การแจ้งเตือน (ถ้าใช้)

- [ ] Settings → Notifications เปิดใช้ → สร้างเหตุการณ์ face → ได้ LINE/Webhook ตามที่ตั้ง
