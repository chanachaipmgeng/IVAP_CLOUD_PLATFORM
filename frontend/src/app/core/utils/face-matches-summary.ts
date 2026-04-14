/** สรุปชื่อจาก detection ที่เป็นใบหน้า (สำหรับตารางอีเวนต์ / รายละเอียด) */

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
