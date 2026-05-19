# AI Vision Platform — Enterprise Architecture Upgrade Plan

จากการวิเคราะห์ Source Code และ Architecture ปัจจุบันของโปรเจกต์ `AI_VISION` (FastAPI + Angular + Python OpenCV Workers) พบว่าระบบออกแบบมาได้ดีสำหรับการทำงานระดับพื้นฐานถึงระดับกลาง แต่เพื่อให้รองรับการทำงานระดับ **Enterprise** (เช่น กล้อง 1,000+ ตัว, ผู้ใช้งานพร้อมกันจำนวนมาก, ข้อมูล Event ระดับล้านรายการต่อวัน) มีจุดที่เป็นคอขวด (Bottlenecks) และสิ่งที่ควรปรับปรุงดังต่อไปนี้ครับ:

## 1. Video Ingestion & Streaming (ระบบรับและส่งวิดีโอ)
> [!WARNING]
> **ปัญหาปัจจุบัน:** การใช้ `cv2.VideoCapture` ถอดรหัสวิดีโอด้วย CPU และการแปลงเฟรมเป็น MJPEG ส่งผ่าน **Redis Pub/Sub** (`stream_channel`) จะทำให้ Redis ค้างเมื่อมีกล้องจำนวนมาก และใช้แบนด์วิดท์มหาศาล

**การปรับปรุงระดับ Enterprise:**
*   **ใช้งาน Media Server ศูนย์กลาง:** นำเข้า **MediaMTX** (หรือ SRS/Janus) มาใช้รับ RTSP จากกล้องโดยตรง
*   **WebRTC สำหรับ Frontend:** เปลี่ยนการเล่นสตรีมบนหน้าเว็บจาก MJPEG / HLS เป็น **WebRTC** ซึ่งจะให้ Latency ต่ำกว่า 500ms โดยไม่กินแบนด์วิดท์ของระบบ Backend
*   **Hardware Decoding:** ให้ Worker ดึงสตรีมความละเอียดต่ำ (Sub-stream) จาก MediaMTX และใช้ NVIDIA DeepStream (NVDEC) หรือ PyAV เพื่อถอดรหัสด้วย GPU แทน CPU (ประหยัด CPU ได้มหาศาล)

## 2. AI Inference Engine (ระบบประมวลผล AI)
> [!WARNING]
> **ปัญหาปัจจุบัน:** `pipeline_runner.py` ทำงาน Inference ทีละเฟรม (Batch Size = 1) ใน Thread ของแต่ละกล้อง ทำให้ GPU (NVIDIA) ถูกใช้งานไม่คุ้มค่า และคิวการรันจะสะสมเมื่อเพิ่มจำนวนกล้อง

**การปรับปรุงระดับ Enterprise:**
*   **Dynamic Batching:** แยกโมเดล AI (YOLOv8, InsightFace) ออกจาก Python Worker ปกติ ไปรันบน **NVIDIA Triton Inference Server** หรือ **Ray Serve**
*   **การทำงาน:** Worker หลายร้อยตัวจะส่งเฟรมภาพ (gRPC) เข้าไปที่ Triton ซึ่ง Triton จะนำภาพมารวมกัน (Batching เช่น ทีละ 16 หรือ 32 ภาพ) แล้วรัน GPU ทีเดียว จะเพิ่ม Throughput ได้ 5-10 เท่า

## 3. Database & Query Performance (ฐานข้อมูล)
> [!CAUTION]
> **ปัญหาปัจจุบัน:** การคำนวณ Spatial Heatmap (`get_spatial_heatmap_payload`) มีการใช้ `jsonb_array_elements(e.payload->'detections')` แบบ On-the-fly หากมีข้อมูลนับล้านแถว Query นี้จะช้ามากและทำให้ Database ทำงานหนัก (CPU/IO Spikes)

**การปรับปรุงระดับ Enterprise:**
*   **Connection Pooling:** เพิ่ม **PgBouncer** ขวางหน้า PostgreSQL เพื่อบริหารจัดการ Connection อย่างมีประสิทธิภาพเมื่อมี API Request เข้ามาพร้อมกันจำนวนมาก
*   **Table Partitioning:** แบ่งพาร์ทิชันตาราง `events` เป็นรายเดือน (เช่น `events_2026_05`) เพื่อลดขนาด Index และทำให้การคิวรีข้อมูลใหม่รวดเร็วขึ้น
*   **OLAP Database (Analytics):** ย้ายการทำ Analytics (Heatmap, Dwell Time) ไปใช้ Time-series DB เช่น **ClickHouse** หรือทำ Materialized Views ใน PostgreSQL ที่อัปเดตแบบ Asynchronous

## 4. Message Broker (ระบบคิว)
> [!NOTE]
> **ปัญหาปัจจุบัน:** ใช้ Redis Pub/Sub (`EVENT_CHANNEL`) ในการส่ง Event ซึ่งไม่มี Persistence หาก Service ตาย ข้อมูล Event ช่วงนั้นจะสูญหาย

**การปรับปรุงระดับ Enterprise:**
*   **Apache Kafka หรือ RabbitMQ:** เปลี่ยนมาใช้ Message Broker แบบทนทาน (Durable) Worker ส่ง Event เข้า Kafka และมี Event Consumer (FastAPI Background Task / Celery) ดึงไปบันทึกลง Database แบบ Bulk Insert ซึ่งจะลดโหลดการ Write DB ได้มาก

## 5. Frontend & UI Optimization (Angular)
> [!TIP]
> **ปัญหาปัจจุบัน:** หน้าจอ Camera Grid หากมีกล้องจำนวนมาก (เช่น 16-32 กล้อง) อาจทำให้ Browser ค้างจากการ Render Component พร้อมๆ กัน

**การปรับปรุงระดับ Enterprise:**
*   **Virtual Scrolling & `@defer`:** ประยุกต์ใช้ Angular `@defer` (Deferrable Views) กับการ์ดกล้องที่ยังไม่แสดงผลบนหน้าจอ และใช้ Virtual Scroll ของ `@angular/cdk` สำหรับมุมมอง Table
*   **State Management & Zoneless:** จัดการสถานะแบบ Real-time ด้วย NgRx SignalStore ผสานกับ Zoneless Angular Architecture (ซึ่งเริ่มทำไปแล้ว) เพื่อไม่ให้เกิด Change Detection ทั่วทั้งหน้าต่าง (Global Check) โดยไม่จำเป็น

---

## สรุปแผนงานที่แนะนำให้ทำก่อน (Quick Wins)
1.  ย้ายโครงสร้าง Database บางส่วนให้เป็น **Table Partitioning** และทำ **Bulk Insert** สำหรับ Events
2.  ติดตั้ง **PgBouncer** เพื่อแก้ปัญหา Connection DB รั่ว/คอขวด
3.  ปรับแต่ง Worker ให้ใช้การทำ **Batching** เบื้องต้นก่อนย้ายไป Triton
4.  นำ **WebRTC** / MediaMTX มาทดแทนการส่งภาพผ่าน Redis Pub/Sub

หากท่านเห็นด้วยกับแนวทางไหนเป็นพิเศษ หรือต้องการให้โฟกัสที่จุดใดก่อน (เช่น เริ่มแก้ Database Query หรือ เริ่มแก้ระบบ Streaming ก่อน) สามารถแจ้งผมเพื่อดำเนินการเขียนโค้ดได้เลยครับ!
