# แก้ปัญหา Face Recognition ใช้ MockFaceModel (InsightFace ไม่โหลด)

ถ้าใน log เห็นข้อความแบบนี้ แปลว่า **InsightFace ยังไม่ถูกใช้** ระบบจะใช้ Mock (embedding จำลอง) ทำให้สแกนหน้า/ลงทะเบียนใบหน้าไม่ตรงกับความจริง และอาจได้ 400 หรือผลไม่ตรง预期

```
WARNING Face embedding: using MockFaceModel (InsightFace not loaded). Result is not for real recognition.
```

---

## 1. ดู log ตอน startup

หลัง deploy ให้ดู log ตอนแอปเริ่มต้น จะมีหนึ่งในสองแบบ:

- **โหลดสำเร็จ:**  
  `InsightFace: import OK (face recognition will use InsightFace buffalo_l)`

- **โหลดไม่สำเร็จ:**  
  `InsightFace: import FAILED - face recognition will use MockFaceModel. ... Install: pip install insightface onnxruntime`

ถ้าเป็นแบบ FAILED ต้องแก้ให้ InsightFace import ได้ (ขั้นตอนด้านล่าง)

---

## 2. สาเหตุที่พบบ่อยและวิธีแก้

### 2.1 Image ใช้ Dockerfile หลัก (ไม่มี GPU)

Dockerfile ใช้ `pip install .` จาก `pyproject.toml` ซึ่งมี `insightface` และ `onnxruntime` อยู่แล้ว ดังนั้นมักจะโหลดได้ถ้า build ล่าสุด

- **แก้:** build image ใหม่แล้วรันใหม่  
  ```bash
  docker compose build --no-cache ivap-service
  docker compose up -d
  ```
- ตรวจว่าใน container ติดตั้งจริงหรือไม่:
  ```bash
  docker compose exec ivap-service pip show insightface onnxruntime
  ```

### 2.2 Image ใช้ Dockerfile.gpu (Production GPU)

`Dockerfile.gpu` ใช้ CUDA 12.8 + PyTorch nightly cu128 และติดตั้ง `insightface` + `onnxruntime-gpu` จาก `requirements-gpu.txt`

- รัน prod แบบ GPU:
  ```bash
  docker compose -f docker-compose.prod.yml -f docker-compose.prod.gpu.yml --env-file .env.prod up -d --build
  ```
- บน host ต้องติดตั้ง **nvidia-container-toolkit** และ driver รองรับ CUDA 12.x
- Build ครั้งแรกอาจใช้เวลานาน (โหลด PyTorch cu128)

### 2.3 Import error ตอนรัน (ใน container)

บาง platform (เช่น ARM, Alpine) อาจไม่มี wheel ที่ตรงกับ `insightface` / `onnxruntime` ทำให้ติดตั้งแล้วยัง import ไม่ได้

- ดูข้อความหลัง `InsightFace: import FAILED` ใน log (จะมี exception อยู่)
- ตรวจใน container:
  ```bash
  docker compose exec ivap-service python -c "import insightface; from insightface.app import FaceAnalysis; print('OK')"
  ```
- ถ้า error ตรงนี้ แก้ตามข้อความ (เช่น ติดตั้ง build tools, ใช้ base image ที่รองรับ หรือใช้ wheel ที่รองรับ platform นั้น)

### 2.4 โหลด model buffalo_l ไม่ได้ (ครั้งแรกที่เรียก face)

ถ้า import สำเร็จแต่ตอนเรียกใช้ face ครั้งแรก error (เช่น โหลด model ไม่ได้) ใน log จะมีบรรทัดประมาณ:

`Face recognition: failed to load InsightFace, using MockFaceModel. Error: ...`

- InsightFace จะดาวน์โหลด model `buffalo_l` ครั้งแรก (ต้องมีเน็ต หรือ copy model ไว้ใน container)
- ตรวจว่า container ออกเน็ตได้ และมีพื้นที่ disk เพียงพอ

---

## 3. เมื่อ add-face ได้ 400 และ “เก็บไปหน้าเดียว”

ถ้า request add-face ส่ง 5 รูป แต่ได้ **400** และรู้สึกว่า “เก็บไปหน้าเดียว”:

1. **ดู response body ของ 400**  
   จะมีข้อความประมาณ  
   `"Failed to enroll any faces. Image 1: ... ; Image 2: ..."`  
   แต่ละส่วนคือเหตุผลที่รูปนั้นไม่ถูกบันทึก (เช่น ใบหน้าซ้ำกับ member อื่น, บันทึก DB ไม่ได้)

2. **ดู log ของ request นั้น**  
   จะมีบรรทัดประมาณ  
   `add_face: no faces enrolled (400). member_id=... reasons: [...]`  
   ใน `reasons` จะเป็น list เหตุผลเดียวกับใน response

3. **ถ้ายังใช้ MockFaceModel อยู่**  
   - ควรแก้ให้ InsightFace โหลดได้ตามหัวข้อ 2  
   - หลังแก้แล้ว rebuild/redeploy แล้วลอง add-face อีกครั้ง (ใช้รูปที่มีใบหน้าชัด 1 คนต่อรูป)

---

## 4. สรุป

| สถานะ | แก้ไข |
|--------|--------|
| Log มี "InsightFace: import FAILED" | ติดตั้ง/แก้ environment ให้ `import insightface` และ `import onnxruntime` ได้ (รวมถึงใน Docker image) |
| Log มี "failed to load InsightFace, using MockFaceModel. Error: ..." | แก้ตาม Error (เน็ต, disk, โหลด model buffalo_l) |
| Add-face ได้ 400 | ดู response body และ log บรรทัด `add_face: no faces enrolled (400). ... reasons:` แล้วแก้ตามเหตุผลนั้น |
