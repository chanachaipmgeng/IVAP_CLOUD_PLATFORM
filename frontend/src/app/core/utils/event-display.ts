import { EventResponse } from '../models';
import { faceMatchesSummary } from './face-matches-summary';

/** Unique detection labels from payload (excludes face:* prefixes unless only faces). */
export function eventDetectionLabels(
  payload: Record<string, unknown> | null | undefined,
): string[] {
  const raw = payload?.['detections'];
  if (!Array.isArray(raw)) return [];
  const out: string[] = [];
  for (const d of raw) {
    if (typeof d !== 'object' || d === null) continue;
    const label = String((d as Record<string, unknown>)['label'] ?? '').trim();
    if (!label) continue;
    const display = label.startsWith('face:') ? label.slice(5).trim() || 'Unknown' : label;
    out.push(display);
  }
  return [...new Set(out)];
}

/** Primary title for list rows — prefer object/face labels over raw event_type. */
export function eventListPrimaryLabel(event: EventResponse): string {
  if (event.event_type === 'face_recognition') {
    const faces = faceMatchesSummary(event.payload);
    return faces !== '—' ? faces : 'Face recognition';
  }
  const labels = eventDetectionLabels(event.payload);
  if (labels.length) {
    const max = 4;
    const head = labels.slice(0, max).join(', ');
    return labels.length > max ? `${head}…` : head;
  }
  return humanizeEventType(event.event_type);
}

/** Secondary line under title (algorithm code when labels are shown). */
export function eventListSecondaryHint(event: EventResponse): string | null {
  const labels = eventDetectionLabels(event.payload);
  if (labels.length && event.event_type !== 'face_recognition') {
    return humanizeEventType(event.event_type);
  }
  return null;
}

function humanizeEventType(code: string): string {
  const t = (code ?? '').trim();
  if (!t) return '—';
  return t.replace(/_/g, ' ');
}
