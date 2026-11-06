# รายงาน Dependencies ที่ไม่ได้ใช้งาน (Unused Dependencies Analysis)

**วันที่วิเคราะห์:** 2025-01-31  
**ขอบเขต:** IVAP_SERVICE (Python/pyproject.toml), IVAP_WEB (Angular/package.json), โฟลเดอร์ root (package.json)

---

## สรุปภาพรวม

| โปรเจกต์ | Dependencies ที่น่าจะไม่ได้ใช้ใน application | หมายเหตุ |
|----------|---------------------------------------------|----------|
| **IVAP_SERVICE** | 14+ packages | บางตัวใช้แค่ใน scripts/ ไม่ใช้ใน src/ |
| **IVAP_WEB** | 3 packages | ไม่มี import หรือใช้ใน template |
| **Root package.json** | ใช้ร่วมกับ IVAP_WEB | มี jspdf, xlsx ซ้ำกับ IVAP_WEB |

---

## 1. IVAP_SERVICE (Python) — pyproject.toml

### 1.1 ไม่พบการ import ใน `src/` (น่าจะลบได้ถ้าไม่ใช้ใน scripts)

| Package | หมายเหตุ |
|---------|----------|
| **matplotlib** | ไม่มี `import matplotlib` หรือ `from matplotlib` ใน src/ |
| **scikit-image** | ไม่มี `import skimage` หรือ `from skimage` ใน src/ |
| **imageio** | ไม่มี import ใน src/ |
| **imageio-ffmpeg** | ไม่มี import ใน src/ (media_server ใช้ subprocess เรียก binary ffmpeg) |
| **python-memcached** | ไม่มี `import memcache` ใน src/ (ใช้ Redis แทน) |
| **loguru** | ไม่มี `import loguru` ใน src/ (ใช้ logging มาตรฐาน) |
| **sentry-sdk** | ไม่มี `import sentry_sdk` ใน src/ |
| **click** | ไม่มี `import click` ใน src/ |
| **python-jose[cryptography]** | ไม่มี `import jose` ใน src/ (ใช้ PyJWT สำหรับ JWT) |
| **python-magic** | ไม่มี `import magic` ใน src/ |
| **chardet** | ไม่มี `import chardet` ใน src/ |
| **ffmpeg-python** | ไม่มี `import ffmpeg` ใน src/ (ใช้ subprocess + binary ffmpeg) |
| **asyncio-mqtt** | ไม่มี `import asyncio_mqtt` ใน src/ |

### 1.2 ใช้เฉพาะใน `scripts/` ไม่ใช้ใน `src/`

| Package | การใช้งาน |
|---------|-----------|
| **tqdm** | ใช้ใน scripts/convert_dataset*.py เท่านั้น |
| **PyYAML** (pyyaml) | ใช้ใน scripts (train_ppe, create_dataset_config, ฯลฯ) ไม่ใช้ใน src/ |
| **huggingface_hub** | ใช้ใน scripts/download_ppe*.py เท่านั้น ไม่ใช้ใน src/ |

**แนะนำ:**  
- ถ้าไม่รัน scripts เหล่านี้ในสภาพแวดล้อม deploy: พิจารณาย้าย packages ในข้อ 1.1 และ 1.2 ไปเป็น optional หรือ dev/scripts-only  
- ถ้ารัน scripts (เช่น train, download model): เก็บไว้ แต่แยกเป็น optional dependency หรือ requirements-scripts.txt

---

## 2. IVAP_WEB (Angular) — package.json

### 2.1 ไม่พบการใช้งานในโค้ดหรือ template

| Package | การตรวจสอบ |
|---------|-------------|
| **ngx-webcam** | ไม่มี `NgxWebcamModule` หรือ `<webcam>` ใน template มีแค่คำว่า "webcam" ใน comment/i18n — **น่าจะลบได้** |
| **angular-draggable-droppable** | ไม่มี import หรือใช้ใน template ใช้ custom `DraggableCardsComponent` แทน — **น่าจะลบได้** |
| **angular-resizable-element** | ไม่มี import หรือใช้ใน template ใช้ custom component แทน — **น่าจะลบได้** |

### 2.2 ใช้แล้ว (สรุป)

- **@asymmetrik/ngx-leaflet**, **leaflet**, **@types/leaflet** — ใช้ใน leaflet-map
- **angular-calendar**, **date-fns** — ใช้ใน calendar
- **angularx-flatpickr**, **flatpickr** — ใช้ใน date-time-picker
- **ngx-echarts**, **echarts** — ใช้ใน chart
- **face-api.js** — ใช้แบบ dynamic import ใน face-detection
- **ngx-toastr** — ใช้ใน login, error-handler, companies
- **ngx-editor** — ใช้ใน advanced-rich-text
- **ngx-filepond**, **filepond** — ใช้ใน file-upload
- **hls.js** — ใช้ใน monitoring, operation-center, face-recognition-live
- **jspdf**, **jspdf-autotable**, **xlsx** — ใช้ใน export, incident-reports
- **swiper** — ใช้ใน swiper-gallery
- **@ngx-translate/core** — ใช้ทั่วโปรเจกต์

---

## 3. Root package.json (โฟลเดอร์โปรเจกต์หลัก)

```json
"dependencies": {
  "@types/jspdf": "^1.3.3",
  "jspdf": "^4.0.0",
  "jspdf-autotable": "^5.0.7",
  "xlsx": "^0.18.5"
}
```

- **หมายเหตุ:** Dependencies เหล่านี้ซ้ำกับ IVAP_WEB (IVAP_WEB มี jspdf, jspdf-autotable, xlsx อยู่แล้ว)  
- **แนะนำ:** ถ้า root ใช้แค่สำหรับ script หรือ tool ร่วมกับ IVAP_WEB อาจย้ายไปใช้ของ IVAP_WEB หรือรวม workspace แทนการซ้ำ

---

## 4. สรุปการดำเนินการที่แนะนำ

### IVAP_SERVICE (Python)

1. **ลบหรือย้ายเป็น optional** (ไม่ใช้ใน src/):  
   `matplotlib`, `scikit-image`, `imageio`, `imageio-ffmpeg`, `python-memcached`, `loguru`, `sentry-sdk`, `click`, `python-jose[cryptography]`, `python-magic`, `chardet`, `ffmpeg-python`, `asyncio-mqtt`
2. **พิจารณาแยกเป็น dev/scripts:**  
   `tqdm`, `pyyaml`, `huggingface_hub` (ใช้เฉพาะใน scripts)

### IVAP_WEB (Angular)

3. **ลบได้ถ้าตรวจแล้วไม่ใช้:**  
   `ngx-webcam`, `angular-draggable-droppable`, `angular-resizable-element`

### Root

4. **ตรวจการใช้งาน:** ถ้า root ไม่ได้รันแอปที่ต้องใช้ jspdf/xlsx โดยตรง พิจารณาลบหรือรวมกับ IVAP_WEB

---

## 5. หมายเหตุ

- การวิเคราะห์ใช้การค้นหา `import` / `from` และการอ้างอิงใน template เท่านั้น  
- บาง package อาจถูกใช้ผ่าน dynamic import หรือ string (เช่น `import('face-api.js')`) ซึ่งได้ตรวจแล้ว  
- ก่อนลบ: แนะนำให้รัน test / build ทั้ง IVAP_SERVICE และ IVAP_WEB เพื่อยืนยันว่าไม่มี break

หากต้องการให้ช่วยดำเนินการลบหรือย้าย dependency เป็นขั้นตอน (เช่น ลบเฉพาะ IVAP_WEB ก่อน) บอกได้เลย
