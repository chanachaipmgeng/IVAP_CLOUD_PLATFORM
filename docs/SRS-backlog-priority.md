# SRS backlog — ลำดับความสำคัญ (ล็อก scope)

อ้างอิงช่องว่างจากการเทียบ SRS กับโคเดฐาน ใช้เป็นแนวทำงานต่อไป

## Must-have แรก (ผลกับการใช้งานจริงสูง)

1. **ROI ใน pipeline** — ลด false positive; เก็บใน `ai_config` กรอง detection/event ฝั่ง worker (มีในโค้ดแล้วหลังรอบนี้)
2. **E-Map** — แปลน + พิกัดกล้อง + แสดงเหตุการณ์บนแผนที่ (รอบนี้: migration + API + หน้าพื้นฐาน)
3. **Video wall** — หลายสตรีมพร้อมกัน (รอบนี้: grid 4 ช่อง เลือก pipeline ต่อช่อง)

## รองลงมา

4. **Smart crop ระหว่างขั้น cascade** — ต่อจาก ROI (ยังไม่ implement ในรอบนี้ถ้าเวลาไม่พอ; อยู่ใน backlog)
5. **Playground วิดีโอ / Webcam** — รอบนี้: ดึงเฟรมจากไฟล์วิดีโอ; webcam ใช้ flow เดิมของ Face enroll หรือขยายทีหลัง
6. **Face enroll ผ่านคิว Redis** — เฉพาะเมื่อต้องการ offload จาก API
7. **กล้องเป็นไฟล์ .mp4 / WebRTC** — โปรโตคอลและ storage แยกโครงการ

## สเกล Superadmin / Observability

8. **คิวและ worker** — API สรุป + หน้า superadmin (รอบนี้: queue length + heartbeat keys ถ้ามี)
