/**
 * Build docs/screen-guide/ivap-screen-guide.html from embedded PAGES.
 * Run from repo root: node scripts/screen-guide/build-html.mjs
 */
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.resolve(__dirname, '../../docs/screen-guide/ivap-screen-guide.html');
const SHOT_SRC = path.resolve(__dirname, '../../docs/product-hub/screenshots');
const SHOT_OUT = path.resolve(__dirname, '../../docs/screen-guide/screenshots');

/** @typedef {{ id: string, title: string, route: string|null, role: string, group: string, purpose: string, usage: string[], parentId: string|null, noShot?: boolean, hasSpec?: boolean }} Page */

/** @type {Page[]} */
const PAGES = [
  // —— Public ——
  { id: 'landing', title: 'Landing', route: '/', role: 'public', group: 'public', parentId: null,
    purpose: 'หน้าแรกสาธารณะ — แนะนำ IVAP Vision (ฟีเจอร์ปัจจุบัน) และนำผู้ใช้ไป login หรือขอสิทธิ์',
    usage: ['แท็บฟีเจอร์: Command Center Map|Wall, Pipelines/PPE preset, AI Studio+drift, MFA, Integration/S3', 'Product tour gallery จากแคปจอจริง', 'Platform mega-menu (Map/Wall/Playback)', 'คลิกเข้าสู่ระบบ → /login หรือขอสิทธิ์ → /register'] },
  { id: 'login', title: 'เข้าสู่ระบบ', route: '/login', role: 'public', group: 'public', parentId: null,
    purpose: 'จุดยืนยันตัวตน — tenant ไป dashboard, superadmin ไป companies',
    usage: ['กรอกอีเมล + รหัส (min 8)', 'เลือกจดจำการเข้าใช้งาน', 'SSO discover จากอีเมล (feature flag)', 'ลิงก์ลืมรหัส / ขอสิทธิ์'] },
  { id: 'register', title: 'ขอสิทธิ์ใช้งาน', route: '/register', role: 'public', group: 'public', parentId: null,
    purpose: 'ส่งคำขอเปิด tenant ใหม่ — รอ platform admin (ไม่สร้างบัญชีทันที)',
    usage: ['กรอกข้อมูลองค์กรและผู้ติดต่อ', 'ส่งคำขอ → success panel', 'กลับ login หรือรอ admin ติดต่อ'] },
  { id: 'forgot-password', title: 'ลืมรหัสผ่าน', route: '/forgot-password', role: 'public', group: 'public', parentId: null,
    purpose: 'ช่วยผู้ใช้ที่ลืมรหัส — ไม่เปิดเผยว่ามีอีเมลในระบบ',
    usage: ['กรอกอีเมลที่ลงทะเบียน', 'รับข้อความยืนยัน (ไม่ว่ามี user หรือไม่)', 'กลับ login'] },
  { id: 'sso-complete', title: 'SSO Callback', route: '/auth/sso-complete', role: 'public', group: 'public', parentId: null, noShot: true,
    purpose: 'แลก access_token จาก OIDC callback เป็น session ในแอป',
    usage: ['ไม่เข้าด้วยมือ — redirect จาก IdP', 'บันทึก token + refresh features', 'ไป dashboard ตาม role'] },
  { id: 'error-403', title: '403 Forbidden', route: '/error/403', role: 'public', group: 'system', parentId: null,
    purpose: 'แจ้ง forbidden — RBAC หรือ guard block',
    usage: ['ลิงก์กลับ dashboard', 'full-page centered'] },
  { id: 'error-404', title: '404 Not Found', route: '**', role: 'public', group: 'system', parentId: null,
    purpose: 'แจ้ง URL ไม่พบ — ทางกลับ dashboard',
    usage: ['auto-redirect 10s', 'ปุ่มกลับ dashboard / history back', 'ไม่มี app shell'] },
  { id: 'error-500', title: '500 Server Error', route: '/error/500', role: 'public', group: 'system', parentId: null,
    purpose: 'แจ้ง server error — retry หรือติดต่อ support',
    usage: ['ปุ่ม retry / กลับหน้าหลัก', 'ใช้เมื่อ global error handler navigate'] },

  // —— Tenant ops ——
  { id: 'dashboard', title: 'แดชบอร์ด', route: '/app/dashboard', role: 'tenant', group: 'ops', parentId: null,
    purpose: 'ศูนย์บัญชาการ (Command Center) — สรุปสถานการณ์ความปลอดภัยของบริษัทในหน้าเดียว',
    usage: ['ดู KPI และกรองช่วงวัน/กล้อง/pipeline', 'กราฟ stacked bar + ป้าย label + ประเภทเหตุการณ์; รายการล่าสุดพร้อม snapshot', 'เลื่อนลง insights (hourly, top pipelines, heatmap) → Analytics เต็มรูปแบบ'] },
  { id: 'analytics', title: 'Analytics', route: '/app/analytics', role: 'tenant', group: 'ops', parentId: null,
    purpose: 'วิเคราะห์เชิงลึกและรายงานผู้บริหาร — layout สอดคล้อง Dashboard + spatial/dwell เฉพาะหน้านี้',
    usage: ['เลือกช่วงวัน (7/30/90/กำหนดเอง) และกรอง pipeline / กล้อง', '§ overview: stacked area + type/status · § patterns: hourly + top pipelines + heatmap', '§ breakdown: bar/radar + ตาราง pipeline · § spatial heatmap + dwell · ส่งออก PDF/Excel/PNG'] },
  { id: 'events', title: 'บันทึกเหตุการณ์', route: '/app/events', role: 'tenant', group: 'ops', parentId: null,
    purpose: 'คลังเหตุการณ์ย้อนหลัง — ตรวจสอบ จัดการสถานะ และสืบค้นหลักฐานภาพ',
    usage: ['กรองตาม pipeline, สถานะ, กล้อง, คำค้นหา และโหมด Face', 'สลับมุมมองการ์ด/ตาราง พร้อม thumbnail', 'Bulk handle / dismiss / delete และเปิดรายละเอียด snapshot'] },
  { id: 'command-center', title: 'Command Center', route: '/app/command-center/map', role: 'tenant', group: 'ops', parentId: null,
    purpose: 'ศูนย์บัญชาการ: เฝ้าระวังบนแผนที่และสลับไปวอลล์หลายกล้องโดยไม่กระจายเมนู',
    usage: ['แท็บ Map / Wall ใน header', 'Map: geo + แผนผังอาคาร, alerts, thumbs สด (สูงสุด 4 players), Handle/Dismiss + Playback deep link', 'Wall: layout 1×1–3×3', '/app/live/wall redirect มาที่ /app/command-center/wall'] },
  { id: 'live-wall', title: 'Video Wall', route: '/app/command-center/wall', role: 'tenant', group: 'ops', parentId: 'command-center',
    purpose: 'มอนิเตอร์หลายช่องพร้อมกันแบบ NOC — ดูหลาย pipeline ในจอเดียว',
    usage: ['เปิดจากแท็บ Wall ใน Command Center (หรือ Live rail)', 'เลือก layout และ pipeline ต่อช่อง', 'legacy /app/live/wall → redirect'] },
  { id: 'playback', title: 'Playback', route: '/app/live/playback', role: 'tenant', group: 'ops', parentId: 'command-center',
    purpose: 'ดูวิดีโอบันทึกย้อนหลัง (Enterprise Recording) และเชื่อมโยงกับเหตุการณ์',
    usage: ['เลือกกล้องและช่วงเวลา — รายการจากตาราง video_recordings', 'รองรับ ?camera_id=&start_date= จากแผง incident', 'เล่นคลิป, seek, scrubber heatmap'] },
  { id: 'live-stream', title: 'Live Stream (Pipeline)', route: '/app/live/:pipelineId', role: 'tenant', group: 'ops', parentId: 'command-center',
    purpose: 'ดูสตรีมสดของ pipeline เดียว พร้อมกรอบ AI และ metadata แบบเรียลไทม์',
    usage: ['เปิดจาก Pipelines หรือ Command Center ขณะ pipeline running', 'ดู bbox overlay บน canvas (WS JPEG + metadata)', 'กล้อง browser: ส่งภาพผ่าน ingest strip; เต็มจอได้'] },
  { id: 'face-monitor', title: 'Face Monitor', route: '/app/face-monitor', role: 'tenant', group: 'ops', parentId: null,
    purpose: 'มอนิเตอร์เฉพาะเหตุการณ์ใบหน้า — สตรีม + บันทึก face_recognition',
    usage: ['เลือก pipeline ที่ใช้ InsightFace / face', 'ดูสตรีมและ log เหตุการณ์ใบหน้าแบบเรียลไทม์', 'ใช้โซนรับแขก / จุดคัดกรองบุคคล'] },

  // —— Tenant config ——
  { id: 'cameras-list', title: 'กล้อง — รายการ', route: '/app/cameras/list', role: 'tenant', group: 'config', parentId: null,
    purpose: 'จัดการแหล่งวิดีโอทั้งหมดของ tenant — ลงทะเบียน ทดสอบ และเชื่อมกับ pipeline',
    usage: ['เพิ่ม/แก้กล้อง RTSP, HTTP, HLS, file, browser', 'ดู preview snapshot บนการ์ด, ping สถานะสตรีม', 'ลิงก์ไป Pipelines ที่ผูกกับกล้อง'] },
  { id: 'cameras-health', title: 'กล้อง — Health', route: '/app/cameras/health', role: 'tenant', group: 'config', parentId: 'cameras-list',
    purpose: 'มุมมอง NOC สุขภาพกล้อง — เห็นทั้งระบบว่าออนไลน์/มีปัญหา',
    usage: ['ดู heatmap / สรุปสถานะ reachability', 'ระบุกล้องที่ต้องแก้ URL หรือเครือข่าย', 'ใช้คู่กับหน้ารายการกล้อง'] },
  { id: 'camera-ingest', title: 'Browser Ingest', route: '/app/cameras/ingest/:feedId', role: 'tenant', group: 'config', parentId: 'cameras-list',
    purpose: 'หน้าเต็มจอสำหรับ push เฟรมจาก browser camera — คู่กับกล้อง protocol browser',
    usage: ['เปิดจาก dialog กล้อง browser หรือ ?feedId=', 'Start webcam → ส่ง JPEG ไป /ws/browser-ingest/{feedId}', 'ใช้ทดสอบก่อนผูก pipeline'] },
  { id: 'pipelines', title: 'Pipelines', route: '/app/pipelines', role: 'tenant', group: 'config', parentId: null,
    purpose: 'หัวใจการตั้งค่า AI — ผูกกล้อง + โมเดล + ai_config แล้ว start/stop worker',
    usage: ['KPI กรอง Running/Stopped/Error · กรอง location/ROI/schedule', 'Preset → dialog กล้อง → ROI อัตโนมัติ · Start poll health จน worker ready', 'Bulk start/stop/duplicate/delete, export CSV/Excel · Restart แถว error · Live'] },
  { id: 'locations', title: 'สถานที่', route: '/app/locations', role: 'tenant', group: 'config', parentId: null,
    purpose: 'จัดกลุ่มกล้องตามอาคาร/โซน — รองรับ E-Map และรายงานตามสถานที่',
    usage: ['สร้าง location และผูกกล้อง', 'อัปโหลดแผนชั้นเพื่อใช้บน E-Map', 'กรองรายงานตามพื้นที่'] },
  { id: 'emap', title: 'E-Map', route: '/app/locations/:id/map', role: 'tenant', group: 'config', parentId: 'locations',
    purpose: 'แผนที่เชิงพื้นที่ — วางตำแหน่งกล้องบน floor plan และเปิดพรีวิว',
    usage: ['อัปโหลด/อัปเดตแผนชั้น (POST floor-plan)', 'ลากจุดกล้องบนแผนที่', 'คลิกจุดเพื่อพรีวิวสตรีมหรือไป pipeline'] },
  { id: 'algorithms', title: 'Algorithm Store', route: '/app/algorithms', role: 'tenant', group: 'config', parentId: null,
    purpose: 'คลังพฤติกรรม AI สำเร็จรูป — เลือก algorithm ไปใส่ใน pipeline',
    usage: ['ค้นหาตามหมวด (PPE, ไฟ, ใบหน้า ฯลฯ)', 'ดู config schema และคำอธิบาย', 'นำ algorithm_code ไปตั้งใน ai_config'] },
  { id: 'ai-models', title: 'โมเดล AI', route: '/app/ai-models', role: 'tenant', group: 'config', parentId: null,
    purpose: 'จัดการน้ำหนักโมเดล (.pt) ระดับบริษัท — อัปโหลด เวอร์ชัน และ rollback',
    usage: ['อัปโหลดน้ำหนักใหม่ (ไม่ทับไฟล์เดิม)', 'ดูประวัติเวอร์ชันและ rollback', 'เลือกโมเดลตอนสร้าง pipeline'] },
  { id: 'users', title: 'ผู้ใช้', route: '/app/users', role: 'tenant', group: 'config', parentId: null,
    purpose: 'จัดการบัญชีผู้ใช้ใน tenant — สิทธิ์ บทบาท และสถานะใบหน้า',
    usage: ['เพิ่ม/แก้ผู้ใช้และกำหนด custom role (RBAC)', 'ดู has_face_enrolled และไปหน้าลงทะเบียนใบหน้า', 'Superadmin เปิดด้วย ?company_id='] },
  { id: 'face-enroll', title: 'ลงทะเบียนใบหน้า', route: '/app/users/:id/face', role: 'tenant', group: 'config', parentId: 'users',
    purpose: 'เก็บ embedding ใบหน้าของผู้ใช้สำหรับจดจำแบบเรียลไทม์',
    usage: ['ถ่ายจาก webcam หรืออัปโหลดภาพหน้าตรง', 'ระบบสร้าง Vector 512 บน users.face_embedding', 'ใช้กับ pipeline InsightFace / face_recognition'] },
  { id: 'company', title: 'ข้อมูลบริษัท', route: '/app/company', role: 'tenant', group: 'config', parentId: null,
    purpose: 'Company admin ดู/แก้ข้อมูลองค์กรของตน (redirect จาก /app/settings/company)',
    usage: ['แก้ชื่อบริษัทและข้อมูลติดต่อ', 'อัปโหลดโลโก้', 'ตั้ง locale / timezone', 'อ่านโควตา/แพ็ก (read-only ตาม backend)'] },

  // —— AI Studio ——
  { id: 'ai-studio-playground', title: 'AI Studio — Playground', route: '/app/ai-studio/playground', role: 'tenant', group: 'ai', parentId: null,
    purpose: 'ทดลองโมเดลก่อนนำขึ้น production — ไม่ต้องสร้าง pipeline',
    usage: ['อัปโหลดภาพหรือคลิปสั้น', 'เลือกโมเดล YOLO / InsightFace — คิว worker', 'แท็บกล้องเปิด preview แล้วตรวจจับจากเฟรมสด', 'ดูผล annotate บน volume playground'] },
  { id: 'ai-studio-datasets', title: 'AI Studio — Datasets', route: '/app/ai-studio/datasets', role: 'tenant', group: 'ai', parentId: null,
    purpose: 'จัดการชุดภาพสำหรับเทรน — เวอร์ชันและ annotation',
    usage: ['สร้าง dataset และอัปโหลดภาพ', 'เข้า annotate editor ต่อภาพ', 'ผูกกับงาน Training'] },
  { id: 'ai-studio-dataset-detail', title: 'AI Studio — Dataset Detail', route: '/app/ai-studio/datasets/:id', role: 'tenant', group: 'ai', parentId: 'ai-studio-datasets',
    purpose: 'จัดการ dataset เดี่ยว — สถิติ labeling, gallery, upload, auto-label, สร้าง training job',
    usage: ['อัปโหลดภาพเดี่ยวหรือ zip', 'ดู KPI / class distribution / versions', 'คลิกภาพใน gallery → Annotation Editor', 'Start training จาก dataset นี้'] },
  { id: 'ai-studio-annotation-editor', title: 'AI Studio — Annotation Editor', route: '/app/ai-studio/datasets/:id/annotate/:imageIndex', role: 'tenant', group: 'ai', parentId: 'ai-studio-dataset-detail', noShot: true,
    purpose: 'วาด/แก้ bbox annotation ในเบราว์เซอร์ — บันทึกเป็น YOLO format',
    usage: ['เลือก class แล้วลากกล่องบน canvas', 'prev/next ภาพ · Save', 'ลบ/ย้ายกล่องจากรายการด้านข้าง', 'กลับไป Dataset Detail', 'แคปอัตโนมัติต้องมี dataset + ภาพใน seed (IVAP_CAPTURE_ONLY=ai-studio-annotation-editor)'] },
  { id: 'ai-studio-training', title: 'AI Studio — Training', route: '/app/ai-studio/training', role: 'tenant', group: 'ai', parentId: null,
    purpose: 'ฝึก fine-tune โมเดล YOLO บน GPU worker แยกจาก inference',
    usage: ['สร้างงานเทรนจาก dataset snapshot', 'ติดตาม metrics / สถานะ, resume จาก last.pt', 'Promote เป็น AIModel ใช้ใน pipeline', 'เปิดรายละเอียด job → /training/:id'] },
  { id: 'ai-studio-training-detail', title: 'AI Studio — Training Detail', route: '/app/ai-studio/training/:id', role: 'tenant', group: 'ai', parentId: 'ai-studio-training',
    purpose: 'ติดตาม training job แบบเรียลไทม์ — progress, loss, log, cancel/resume, promote',
    usage: ['ดู status + progress bar + loss/mAP curve', 'Cancel / Resume / Download artifacts', 'Promote weights เป็น AIModel หลังจบ', 'Live log ผ่าน WebSocket'] },
  { id: 'ai-studio-compare', title: 'AI Studio — Compare', route: '/app/ai-studio/compare', role: 'tenant', group: 'ai', parentId: null,
    purpose: 'เทียบโมเดล YOLO สองตัวจากผลประเมินล่าสุดที่เสร็จแล้ว',
    usage: ['เลือกโมเดลซ้ายและขวา', 'สั่งประเมินบนชุดข้อมูลถ้ายังไม่มีผล', 'ดู mAP และ AP50 ต่อคลาส'] },
  { id: 'ai-studio-drift-alerts', title: 'AI Studio — Drift Alerts', route: '/app/ai-studio/drift-alerts', role: 'tenant', group: 'ai', parentId: null,
    purpose: 'ติดตาม anomaly/drift ต่อ pipeline — acknowledge และ resolve',
    usage: ['ดู alert open/acknowledged', 'Acknowledge แล้ว Resolve หลังตรวจสอบ', 'ใช้คู่ enterprise MLOps'] },

  // —— Settings shell (virtual) ——
  { id: 'settings', title: 'Settings', route: '/app/settings', role: 'tenant', group: 'settings', parentId: null, noShot: true,
    purpose: 'ศูนย์ตั้งค่า tenant — แท็บย่อยทางซ้าย (section rail)',
    usage: ['เลือกแท็บจาก rail ซ้าย', 'บางแท็บต้อง settings:write / models:write / integrations', 'Unsaved changes guard ก่อนออก'] },
  { id: 'settings-notifications', title: 'Settings — แจ้งเตือน', route: '/app/settings/notifications', role: 'tenant', group: 'settings', parentId: 'settings',
    purpose: 'ตั้งค่าช่องทางแจ้งเตือนเมื่อมีเหตุการณ์ใหม่',
    usage: ['เปิด/ปิด LINE, Webhook, Telegram, Discord, Email', 'กำหนดผู้รับอีเมลต่อ tenant', 'ทดสอบส่ง (test-notification)'] },
  { id: 'settings-ai', title: 'Settings — AI Thresholds', route: '/app/settings/ai', role: 'tenant', group: 'settings', parentId: 'settings',
    purpose: 'ค่า default inference ระดับบริษัท — pipeline ใหม่ inherit',
    usage: ['ปรับ confidence / NMS / face threshold (0–1)', 'Save → PUT /settings/ai-config', 'ใช้หลังทดสอบ false positive บนสนาม'] },
  { id: 'settings-security', title: 'Settings — Security', route: '/app/settings/security', role: 'tenant', group: 'settings', parentId: 'settings',
    purpose: 'นโยบาย session ต่อ tenant — idle logout + warning lead',
    usage: ['ตั้ง idle_timeout_minutes (5–480)', 'ตั้ง idle_warning_lead_minutes', 'ดู platform JWT TTL (read-only)'] },
  { id: 'settings-retention', title: 'Settings — Retention', route: '/app/settings/retention', role: 'tenant', group: 'settings', parentId: 'settings',
    purpose: 'กำหนดจำนวนวันที่เก็บข้อมูลแต่ละชนิดก่อนลบอัตโนมัติ',
    usage: ['ตั้งวันเก็บ events / recordings / clips / snapshots', 'ตั้งวันเก็บ playground / exports / camera_streams / floor_plans', 'ค่าว่าง = ค่าเริ่มต้นแพลตฟอร์ม (ต้อง settings:write)'] },
  { id: 'settings-worker', title: 'Settings — Worker', route: '/app/settings/worker', role: 'tenant', group: 'settings', parentId: 'settings',
    purpose: 'สั่ง reload inference worker หลังอัปโหลด .pt',
    usage: ['ดู worker heartbeat table', 'Reload all / per worker', 'ต้อง models:write'] },
  { id: 'settings-api-keys', title: 'Settings — API Keys', route: '/app/settings/api-keys', role: 'tenant', group: 'settings', parentId: 'settings',
    purpose: 'คีย์สำหรับ integration ภายนอก',
    usage: ['สร้าง key + scopes', 'Secret แสดงครั้งเดียวใน dialog', 'Revoke key เก่าเมื่อ rotate'] },
  { id: 'settings-data-exports', title: 'Settings — Data Exports', route: '/app/settings/data-exports', role: 'tenant', group: 'settings', parentId: 'settings',
    purpose: 'ขอ export ข้อมูล tenant แบบ batch',
    usage: ['New export (gdpr_full)', 'ดาวน์โหลดเมื่อ completed', 'enterprise pack'] },
  { id: 'settings-delivery-logs', title: 'Settings — Delivery Logs', route: '/app/settings/delivery-logs', role: 'tenant', group: 'settings', parentId: 'settings',
    purpose: 'debug LINE/webhook/email delivery',
    usage: ['ดู channel + status + latency/error', 'คู่กับ notifications test และ integration'] },
  { id: 'settings-integration', title: 'Settings — Data Integration', route: '/app/settings/integration', role: 'tenant', group: 'settings', parentId: 'settings',
    purpose: 'ส่งข้อมูลเหตุการณ์ออกระบบ (SIEM, ลูกค้า, Kafka) แบบมี delivery log',
    usage: ['สร้าง integration endpoint + mapping', 'เลือก transport (HTTP / Kafka) และ media mode', 'ดู delivery logs และ retry'] },
  { id: 'settings-enterprise', title: 'Settings — Enterprise', route: '/app/settings/enterprise', role: 'tenant', group: 'settings', parentId: 'settings',
    purpose: 'ฟีเจอร์ระดับองค์กร — บทบาท โควตา SSO และนโยบาย',
    usage: ['สร้าง custom roles และกำหนด permissions', 'ตั้งค่า SSO / session policy (ตามที่เปิด)', 'จัดการโควตาและฟีเจอร์ enterprise'] },
  { id: 'profile', title: 'โปรไฟล์', route: '/app/profile', role: 'tenant', group: 'system', parentId: null,
    purpose: 'self-service บัญชี — ดู email/role และเปลี่ยน password',
    usage: ['ดู email / role', 'แก้ชื่อ-นามสกุล (PUT /users/me)', 'เปลี่ยนรหัส (old + new + confirm)', 'Superadmin ใช้ /superadmin/profile (UI เดียวกัน)'] },

  // —— Superadmin ——
  { id: 'superadmin-companies', title: 'Superadmin — บริษัท', route: '/superadmin/companies', role: 'superadmin', group: 'platform', parentId: null,
    purpose: 'บริหารผู้เช่า (tenant) ทั้งแพลตฟอร์ม — สร้างบริษัท จัดการสมาชิก และเปิด/ปิดฟีเจอร์เฉพาะบริษัท',
    usage: ['สร้าง/แก้ company', 'Manage members → /app/users?company_id=', 'เปิดโมเดล AI ของบริษัท', 'Feature overrides Inherit/On/Off → merge เข้า /system/features'] },
  { id: 'superadmin-users', title: 'Superadmin — ผู้ใช้ทั้งระบบ', route: '/superadmin/users', role: 'superadmin', group: 'platform', parentId: null,
    purpose: 'ดูผู้ใช้ข้ามทุกบริษัท — ค้นหาและกรองระดับแพลตฟอร์ม',
    usage: ['กรองตามบริษัท / role / ค้นหา', 'ไปจัดการรายละเอียดใน tenant', 'ใช้สำหรับ support และ audit'] },
  { id: 'superadmin-models', title: 'Superadmin — Global Models', route: '/superadmin/models', role: 'superadmin', group: 'platform', parentId: null,
    purpose: 'แจกจ่ายน้ำหนักโมเดลให้หลาย tenant (เช่น PPE Starter pack)',
    usage: ['สร้าง global model — ทุกบริษัทหรือรายเดียว', 'อัปโหลด .pt และดู versions', 'สนับสนุน SaaS model catalog'] },
  { id: 'superadmin-observability', title: 'Superadmin — Observability', route: '/superadmin/observability', role: 'superadmin', group: 'platform', parentId: null,
    purpose: 'มอนิเตอร์สุขภาพแพลตฟอร์ม — คิว worker และ Redis',
    usage: ['ดูความยาวคิว inference / training', 'ตรวจสอบก่อน incident', 'คู่กับ Prometheus/Grafana'] },
  { id: 'superadmin-logs', title: 'Superadmin — System Health', route: '/superadmin/logs', role: 'superadmin', group: 'platform', parentId: null,
    purpose: 'แดชบอร์ดสุขภาพ API, DB, Redis, GPU, Prometheus',
    usage: ['Refresh ดูสถานะ 5 services', 'ใช้ก่อน incident / go-live smoke', 'คู่ Observability (คิว Redis)'] },
  { id: 'superadmin-audit', title: 'Superadmin — Audit Logs', route: '/superadmin/audit-logs', role: 'superadmin', group: 'platform', parentId: null,
    purpose: 'ตรวจสอบการกระทำของผู้ใช้ระดับแพลตฟอร์ม',
    usage: ['กรอง action / ผู้ใช้ / ช่วงเวลา', 'สืบค้นการเปลี่ยนแปลงสำคัญ', 'รองรับ compliance'] },
  { id: 'superadmin-flags', title: 'Superadmin — Feature Flags', route: '/superadmin/feature-flags', role: 'superadmin', group: 'platform', parentId: null,
    purpose: 'เปิด/ปิดฟีเจอร์ระดับระบบโดยไม่ deploy ใหม่',
    usage: ['สลับ Kafka, ClickHouse, Triton, RBAC ฯลฯ', 'สอดคล้อง env ENABLE_* และ /system/features', 'ทดสอบ rollout ฟีเจอร์'] },
  { id: 'superadmin-docs', title: 'Superadmin — Docs Hub', route: '/superadmin/docs/product-overview', role: 'superadmin', group: 'platform', parentId: null,
    purpose: 'อ่านเอกสาร repo ในแอป — Product Hub, architecture, runbooks',
    usage: ['left nav 6 กลุ่มเอกสาร', 'HTML hubs ใน iframe, .md ใน ngx-markdown', 'default → product-overview'] },
];

const ROLE_LABEL = { public: 'Public', tenant: 'Tenant', superadmin: 'Superadmin' };
const ROLE_ORDER = ['public', 'tenant', 'superadmin'];

const BUILD_META = {
  builtAt: new Date().toISOString().slice(0, 10),
  theme: 'light',
  crop: '#main-content',
  viewport: '1440×900',
  note: 'Tenant/superadmin แคป content only · Public/auth/error = viewport เต็ม · landing = full-page',
};

/** Public full-viewport pages (no #main-content crop) */
const FULL_VIEWPORT_IDS = new Set([
  'login', 'register', 'forgot-password', 'error-403', 'error-404', 'error-500',
]);
const FULL_PAGE_IDS = new Set(['landing']);

const html = `<!DOCTYPE html>
<html lang="th">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>IVAP — คู่มือหน้าจอ</title>
  <style>
    :root {
      --bg: #0f1419; --panel: #1a222c; --panel2: #121820; --text: #e8eef4; --muted: #9aa8b5;
      --line: #2a3542; --amber: #f0a500; --amber-dim: color-mix(in srgb, var(--amber) 18%, transparent);
      --child: #6b8cae; --focus: #f0a500;
    }
    * { box-sizing: border-box; }
    html, body { height: 100%; }
    body {
      margin: 0; font-family: "Segoe UI", system-ui, sans-serif;
      background: var(--bg); color: var(--text); line-height: 1.45;
      display: flex; flex-direction: column;
    }
    a { color: var(--amber); }
    code { font-family: ui-monospace, Consolas, monospace; font-size: 0.85em; }
    header.app-bar {
      flex: 0 0 auto; padding: 0.85rem 1.25rem; border-bottom: 1px solid var(--line);
      background: var(--panel); display: flex; flex-wrap: wrap; gap: 0.75rem 1.25rem; align-items: center;
    }
    header.app-bar h1 { margin: 0; font-size: 1.15rem; font-weight: 650; }
    header.app-bar .sub { color: var(--muted); font-size: 0.85rem; width: 100%; margin: 0; }
    .toolbar { display: flex; flex-wrap: wrap; gap: 0.5rem; align-items: center; margin-left: auto; }
    .chips { display: flex; flex-wrap: wrap; gap: 0.35rem; }
    .chip {
      border: 1px solid var(--line); background: transparent; color: var(--muted);
      padding: 0.28rem 0.7rem; border-radius: 999px; cursor: pointer; font-size: 0.82rem;
    }
    .chip:hover { border-color: var(--amber); color: var(--text); }
    .chip.active { background: var(--amber-dim); border-color: var(--amber); color: var(--amber); font-weight: 600; }
    #search {
      background: var(--panel2); border: 1px solid var(--line); color: var(--text);
      padding: 0.4rem 0.7rem; border-radius: 6px; min-width: 200px; font-size: 0.9rem;
    }
    #search:focus { outline: 1px solid var(--focus); border-color: var(--focus); }
    .layout {
      flex: 1 1 auto; display: grid; grid-template-columns: 280px 1fr;
      min-height: 0; max-width: 1400px; width: 100%; margin: 0 auto;
    }
    @media (max-width: 900px) {
      .layout { grid-template-columns: 1fr; }
      aside.toc { max-height: 240px; border-right: none; border-bottom: 1px solid var(--line); }
    }
    aside.toc {
      overflow: auto; border-right: 1px solid var(--line); background: var(--panel2);
      padding: 0.75rem 0.5rem 1.5rem;
    }
    .toc-role {
      margin: 0.65rem 0.4rem 0.25rem; font-size: 0.7rem; letter-spacing: 0.06em;
      text-transform: uppercase; color: var(--muted); font-weight: 700;
    }
    .toc-item {
      display: block; width: 100%; text-align: left; border: none; background: transparent;
      color: var(--text); padding: 0.35rem 0.55rem; border-radius: 5px; cursor: pointer;
      font-size: 0.82rem; line-height: 1.3;
    }
    .toc-item:hover { background: color-mix(in srgb, var(--amber) 10%, transparent); }
    .toc-item.active { background: var(--amber-dim); color: var(--amber); }
    .toc-item.child { padding-left: 1.35rem; color: var(--muted); font-size: 0.78rem; }
    .toc-item.child.depth-2 { padding-left: 2.1rem; }
    .toc-item .mark { color: var(--child); font-size: 0.7rem; margin-right: 0.25rem; }
    main.detail { overflow: auto; padding: 1.25rem 1.5rem 2.5rem; }
    .empty { color: var(--muted); padding: 2rem 0; }
    .card {
      background: var(--panel); border: 1px solid var(--line); border-radius: 8px;
      overflow: hidden; max-width: 960px;
    }
    .card-shot {
      background: #0b1015; border-bottom: 1px solid var(--line); min-height: 160px;
      display: flex; align-items: center; justify-content: center; position: relative;
    }
    .card-shot img { display: block; width: 100%; max-height: 520px; object-fit: contain; background: #000; }
    .shot-caption {
      padding: 0.35rem 0.75rem; font-size: 0.72rem; color: var(--muted);
      border-top: 1px solid var(--line); background: var(--panel2); text-align: center;
    }
    .build-meta {
      font-size: 0.75rem; color: var(--muted); margin: 0.15rem 0 0; max-width: 52rem;
    }
    .card-shot .ph {
      color: var(--muted); font-size: 0.9rem; padding: 2rem; text-align: center;
    }
    .card-body { padding: 1.1rem 1.25rem 1.4rem; }
    .badges { display: flex; flex-wrap: wrap; gap: 0.4rem; margin-bottom: 0.55rem; }
    .badge {
      display: inline-block; padding: 0.12rem 0.5rem; border-radius: 999px;
      font-size: 0.72rem; font-weight: 650; border: 1px solid var(--line); color: var(--muted);
    }
    .badge.role-public { color: #8ec8ff; border-color: #3a5a7a; }
    .badge.role-tenant { color: #3dd68c; border-color: #2a5a45; }
    .badge.role-superadmin { color: #f0a500; border-color: #6a5020; }
    .badge.child { color: var(--child); }
    .card-body h2 { margin: 0 0 0.35rem; font-size: 1.35rem; }
    .route { color: var(--muted); font-size: 0.88rem; margin-bottom: 0.85rem; }
    .section-title {
      margin: 0.9rem 0 0.35rem; font-size: 0.75rem; letter-spacing: 0.05em;
      text-transform: uppercase; color: var(--muted); font-weight: 700;
    }
    .purpose { margin: 0; }
    .usage { margin: 0.25rem 0 0; padding-left: 1.15rem; }
    .usage li { margin: 0.25rem 0; }
    .links { margin-top: 1rem; font-size: 0.88rem; }
    .meta-count { color: var(--muted); font-size: 0.8rem; }
  </style>
</head>
<body>
  <header class="app-bar">
    <div>
      <h1>IVAP — คู่มือหน้าจอ</h1>
      <p class="sub">วัตถุประสงค์ · วิธีใช้งาน · แคปจริง · หน้าหลักและหน้าลูก · กรองตาม role</p>
      <p class="build-meta">อัปเดต ${BUILD_META.builtAt} · แคป ${BUILD_META.theme} · ${BUILD_META.crop} · viewport ${BUILD_META.viewport} · ${BUILD_META.note}</p>
    </div>
    <div class="toolbar">
      <div class="chips" id="role-chips"></div>
      <input id="search" type="search" placeholder="ค้นหาชื่อ / route / วัตถุประสงค์…" autocomplete="off" />
      <span class="meta-count" id="count"></span>
    </div>
  </header>
  <div class="layout">
    <aside class="toc" id="toc" aria-label="สารบัญหน้าจอ"></aside>
    <main class="detail" id="detail">
      <p class="empty">เลือกหน้าจากสารบัญด้านซ้าย</p>
    </main>
  </div>
  <script>
    const PAGES = ${JSON.stringify(PAGES, null, 2)};
    const ROLE_LABEL = ${JSON.stringify(ROLE_LABEL)};
    const ROLE_ORDER = ${JSON.stringify(ROLE_ORDER)};
    const BUILD_META = ${JSON.stringify(BUILD_META)};
    const FULL_VIEWPORT_IDS = new Set(${JSON.stringify([...FULL_VIEWPORT_IDS])});
    const FULL_PAGE_IDS = new Set(${JSON.stringify([...FULL_PAGE_IDS])});
    const SHOT_BASE = "screenshots/";

    const byId = Object.fromEntries(PAGES.map((p) => [p.id, p]));
    let roleFilter = "all";
    let query = "";
    let selectedId = null;

    function depthOf(p) {
      let d = 0;
      let cur = p;
      while (cur?.parentId) {
        d += 1;
        cur = byId[cur.parentId];
        if (d > 5) break;
      }
      return d;
    }

    function matches(p) {
      if (roleFilter !== "all" && p.role !== roleFilter) return false;
      const q = query.trim().toLowerCase();
      if (!q) return true;
      const hay = [p.id, p.title, p.route || "", p.purpose, ...(p.usage || [])].join(" ").toLowerCase();
      return hay.includes(q);
    }

    function visibleRootsAndChildren() {
      const visible = new Set(PAGES.filter(matches).map((p) => p.id));
      // Keep ancestors of matches so hierarchy stays readable
      for (const id of [...visible]) {
        let cur = byId[id];
        while (cur?.parentId) {
          visible.add(cur.parentId);
          cur = byId[cur.parentId];
        }
      }
      return visible;
    }

    function childrenOf(parentId) {
      return PAGES.filter((p) => p.parentId === parentId);
    }

    function renderChips() {
      const el = document.getElementById("role-chips");
      const opts = [{ id: "all", label: "ทั้งหมด" }, ...ROLE_ORDER.map((r) => ({ id: r, label: ROLE_LABEL[r] }))];
      el.innerHTML = opts.map((o) =>
        \`<button type="button" class="chip \${roleFilter === o.id ? "active" : ""}" data-role="\${o.id}">\${o.label}</button>\`
      ).join("");
      el.querySelectorAll(".chip").forEach((btn) => {
        btn.addEventListener("click", () => {
          roleFilter = btn.dataset.role;
          render();
        });
      });
    }

    function appendTree(frag, parentId, visible, depth) {
      const kids = childrenOf(parentId).filter((p) => visible.has(p.id));
      for (const p of kids) {
        if (roleFilter !== "all" && p.role !== roleFilter && !visible.has(p.id)) continue;
        // When filtering by role, only show pages of that role (ancestors already added)
        if (roleFilter !== "all" && p.role !== roleFilter) {
          // still show virtual parents that group children of this role
          const hasVisibleDesc = PAGES.some((x) => {
            let c = x;
            while (c) {
              if (c.parentId === p.id && matches(c)) return true;
              c = c.parentId ? byId[c.parentId] : null;
              if (!c) break;
            }
            return false;
          });
          if (!hasVisibleDesc && !matches(p)) continue;
        }
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "toc-item" + (depth > 0 ? " child" : "") + (depth > 1 ? " depth-2" : "") + (p.id === selectedId ? " active" : "");
        btn.dataset.id = p.id;
        const mark = depth > 0 ? '<span class="mark">↳</span>' : "";
        btn.innerHTML = mark + escapeHtml(p.title);
        btn.addEventListener("click", () => {
          selectedId = p.id;
          render();
          document.getElementById("detail").scrollTop = 0;
        });
        frag.appendChild(btn);
        appendTree(frag, p.id, visible, depth + 1);
      }
    }

    function renderToc() {
      const toc = document.getElementById("toc");
      toc.innerHTML = "";
      const visible = visibleRootsAndChildren();
      const matched = PAGES.filter(matches);
      document.getElementById("count").textContent = matched.length + " หน้า";

      for (const role of ROLE_ORDER) {
        if (roleFilter !== "all" && roleFilter !== role) continue;
        const roots = PAGES.filter((p) => p.role === role && !p.parentId && visible.has(p.id));
        if (!roots.length) continue;
        const label = document.createElement("div");
        label.className = "toc-role";
        label.textContent = ROLE_LABEL[role];
        toc.appendChild(label);
        const frag = document.createDocumentFragment();
        for (const root of roots) {
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "toc-item" + (root.id === selectedId ? " active" : "");
          btn.dataset.id = root.id;
          btn.textContent = root.title;
          btn.addEventListener("click", () => {
            selectedId = root.id;
            render();
            document.getElementById("detail").scrollTop = 0;
          });
          frag.appendChild(btn);
          appendTree(frag, root.id, visible, 1);
        }
        toc.appendChild(frag);
      }

      if (!selectedId || !visible.has(selectedId)) {
        const first = matched[0] || PAGES.find((p) => visible.has(p.id));
        selectedId = first?.id || null;
      }
    }

    function escapeHtml(text) {
      return String(text ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
    }

    function shotCaptionFor(p) {
      if (p.noShot) return "";
      if (FULL_PAGE_IDS.has(p.id)) return "แคป: full-page scroll · ธีม " + BUILD_META.theme;
      if (FULL_VIEWPORT_IDS.has(p.id)) return "แคป: viewport " + BUILD_META.viewport + " · ธีม " + BUILD_META.theme;
      return "แคป: " + BUILD_META.crop + " · ธีม " + BUILD_META.theme + " · viewport " + BUILD_META.viewport;
    }

    function renderDetail() {
      const main = document.getElementById("detail");
      const p = selectedId ? byId[selectedId] : null;
      if (!p) {
        main.innerHTML = '<p class="empty">ไม่พบหน้าตามตัวกรอง</p>';
        return;
      }
      const parent = p.parentId ? byId[p.parentId] : null;
      const kids = childrenOf(p.id);
      const shotId = p.shotId || p.id;
      const shotSrc = p.noShot ? null : SHOT_BASE + shotId + ".png";
      const usage = (p.usage || []).map((u) => "<li>" + escapeHtml(u) + "</li>").join("");
      const caption = shotCaptionFor(p);
      const shotHtml = shotSrc
        ? \`<img src="\${shotSrc}" alt="\${escapeHtml(p.title)}" loading="lazy" onerror="this.replaceWith(Object.assign(document.createElement('div'),{className:'ph',textContent:'ยังไม่มีแคป — รัน capture-product-hub-screenshots.ps1 -Light'}))" />\${caption ? '<div class="shot-caption">' + escapeHtml(caption) + '</div>' : ''}\`
        : '<div class="ph">ไม่มีแคปอัตโนมัติ (หน้าชั่วคราว / โหนดกลุ่ม / ต้อง seed dataset)</div>';

      main.innerHTML = \`
        <article class="card">
          <div class="card-shot">\${shotHtml}</div>
          <div class="card-body">
            <div class="badges">
              <span class="badge role-\${p.role}">\${ROLE_LABEL[p.role] || p.role}</span>
              <span class="badge">\${escapeHtml(p.group)}</span>
              \${parent ? '<span class="badge child">หน้าลูกของ ' + escapeHtml(parent.title) + "</span>" : '<span class="badge">หน้าหลัก</span>'}
            </div>
            <h2>\${escapeHtml(p.title)}</h2>
            <div class="route"><code>\${escapeHtml(p.route || "(ไม่มี route — โหนดกลุ่ม)")}</code> · id: <code>\${escapeHtml(p.id)}</code></div>
            <div class="section-title">วัตถุประสงค์</div>
            <p class="purpose">\${escapeHtml(p.purpose)}</p>
            <div class="section-title">วิธีการใช้งาน</div>
            <ul class="usage">\${usage || "<li>—</li>"}</ul>
            \${kids.length ? '<div class="section-title">หน้าลูก</div><ul class="usage">' +
              kids.map((c) => '<li><a href="#" data-goto="' + escapeHtml(c.id) + '">' + escapeHtml(c.title) + "</a> · <code>" + escapeHtml(c.route || "") + "</code></li>").join("") +
              "</ul>" : ""}
            <div class="links">
              \${p.id === "settings"
                ? '<span class="route">โหนดกลุ่ม — เลือกแท็บลูกจากสารบัญ</span>'
                : '<a href="../screens/' + encodeURIComponent(p.id) + '.md">รายละเอียดสเปก (docs/screens)</a>'}
              · <a href="../product-hub/ivap-product-overview.html">Product Hub</a>
            </div>
          </div>
        </article>
      \`;
      main.querySelectorAll("[data-goto]").forEach((a) => {
        a.addEventListener("click", (e) => {
          e.preventDefault();
          selectedId = a.getAttribute("data-goto");
          render();
          main.scrollTop = 0;
        });
      });
    }

    function render() {
      renderChips();
      renderToc();
      renderDetail();
    }

    document.getElementById("search").addEventListener("input", (e) => {
      query = e.target.value;
      render();
    });

    selectedId = PAGES.find((p) => !p.parentId)?.id || PAGES[0]?.id;
    render();
  </script>
</body>
</html>
`;

fs.mkdirSync(path.dirname(OUT), { recursive: true });
fs.writeFileSync(OUT, html, 'utf8');

function syncShotsForGuide() {
  fs.mkdirSync(SHOT_OUT, { recursive: true });
  const needed = new Set(
    PAGES.filter((p) => !p.noShot).map((p) => `${p.shotId || p.id}.png`),
  );
  let copied = 0;
  let missing = 0;
  for (const file of needed) {
    const src = path.join(SHOT_SRC, file);
    const dst = path.join(SHOT_OUT, file);
    if (!fs.existsSync(src)) {
      missing += 1;
      continue;
    }
    fs.copyFileSync(src, dst);
    copied += 1;
  }
  const orphans = fs.readdirSync(SHOT_OUT).filter((f) => f.endsWith('.png') && !needed.has(f));
  for (const file of orphans) {
    fs.unlinkSync(path.join(SHOT_OUT, file));
  }
  console.log(`Synced ${copied} screenshots → docs/screen-guide/screenshots/ (${missing} missing source)`);
}

syncShotsForGuide();
console.log(`Wrote ${OUT}`);
console.log(`Pages: ${PAGES.length}`);
