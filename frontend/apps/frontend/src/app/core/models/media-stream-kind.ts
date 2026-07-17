/**
 * ประเภทแหล่งสื่อ — ใช้กับตัวเล่นกลาง (badge / analytics) แยกจากกลไกล่างจริง
 */
export enum MediaStreamKind {
  /** ไฟล์บันทึก / playback */
  Html5Recording = 'html5_recording',
  /** คลิปจากเหตุการณ์ */
  Html5EventClip = 'html5_event_clip',
  /** ภาพ snapshot จากเหตุการณ์ */
  EventSnapshot = 'event_snapshot',
  /** พรีวิววิดีโอใน AI Studio playground */
  Html5Playground = 'html5_playground',
  /** ภาพผลลัพธ์ inference ใน Playground */
  PlaygroundResult = 'playground_result',
  /** getUserMedia ใน dialog ลงทะเบียนใบหน้า */
  Html5FaceEnrollWebcam = 'html5_face_enroll_webcam',
  /** Worker → WebSocket ตาม pipeline (ดูสด / face monitor / วอลล์) */
  PipelineWebSocket = 'pipeline_ws',
  /** พรีวิวกล้อง: API start preview + WS ตาม session */
  CameraWorkerPreview = 'camera_worker_preview',
  /** ช่องบนวิดีโอวอลล์ (pipeline WS) */
  VideoWallSlot = 'video_wall_slot',
  /** ส่งเฟรมจากเบราว์เซอร์เข้า worker (inline ingest) */
  BrowserWebcamIngest = 'browser_webcam_ingest',
  /** กล้อง ngx-webcam (จับเฟรมเดียวใน Playground) */
  WebcamNgxCapture = 'webcam_ngx_capture',
  /** WebRTC stream directly from MediaMTX */
  WebRTC = 'webrtc',
}

/** คีย์ i18n ใต้ `MEDIA_STREAM_KIND.*` */
export function mediaStreamKindI18nKey(kind: MediaStreamKind): string {
  return `MEDIA_STREAM_KIND.${kind}`;
}
