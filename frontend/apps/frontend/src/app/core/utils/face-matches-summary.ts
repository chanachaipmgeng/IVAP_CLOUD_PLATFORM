/** สรุปชื่อจาก detection ที่เป็นใบหน้า (สำหรับตารางอีเวนต์ / รายละเอียด) */

function isFaceDetection(d: unknown): d is Record<string, unknown> {
  return typeof d === 'object' && d !== null && String((d as Record<string, unknown>)['label'] ?? '').startsWith('face');
}

function isUnknownFace(d: Record<string, unknown>): boolean {
  const m = d['matched_user'];
  const id = d['matched_user_id'];
  const hasName = m != null && String(m).trim() !== '';
  const hasId = id != null && String(id).trim() !== '';
  return !hasName && !hasId;
}

/** มี detection ใบหน้าที่ยังไม่จับคู่ผู้ใช้ (ใช้เปิดบล็อกลงทะเบียนจาก snapshot) */
export function hasUnknownFaceDetection(payload: Record<string, unknown> | null | undefined): boolean {
  const raw = payload?.['detections'];
  if (!Array.isArray(raw)) return false;
  return raw.some((d) => isFaceDetection(d) && isUnknownFace(d as Record<string, unknown>));
}

/** จำนวนใบหน้า unknown ใน payload (แจ้งเตือนเมื่อมีหลายใบ) */
export function unknownFaceDetectionCount(payload: Record<string, unknown> | null | undefined): number {
  const raw = payload?.['detections'];
  if (!Array.isArray(raw)) return 0;
  let n = 0;
  for (const d of raw) {
    if (isFaceDetection(d) && isUnknownFace(d as Record<string, unknown>)) n++;
  }
  return n;
}

export function faceMatchesSummary(payload: Record<string, unknown> | null | undefined): string {
  const raw = payload?.['detections'];
  if (!Array.isArray(raw) || raw.length === 0) return '—';
  const faces = raw.filter((d) => String((d as Record<string, unknown>)['label'] ?? '').startsWith('face'));
  if (!faces.length) return '—';
  const names = faces.map((d) => {
    const m = (d as Record<string, unknown>)['matched_user'];
    return m != null && String(m).trim() !== '' ? String(m) : 'Unknown';
  });
  return [...new Set(names)].join(', ');
}
