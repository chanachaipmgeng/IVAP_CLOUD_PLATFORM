import { EventResponse } from '../models';
import type { TranslateService } from '@ngx-translate/core';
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
  const names = smokingIdentityNames(event.payload);
  if (labels.length) {
    const max = 4;
    const head = labels.slice(0, max).join(', ');
    const title = labels.length > max ? `${head}…` : head;
    return names ? `${title} · ${names}` : title;
  }
  return humanizeEventType(event.event_type);
}

/** Names attached to smoking detections after identity matching. */
export function smokingIdentityNames(payload: Record<string, unknown> | null | undefined): string {
  const raw = payload?.['detections'];
  if (!Array.isArray(raw)) return '';
  const names: string[] = [];
  for (const d of raw) {
    if (typeof d !== 'object' || d === null) continue;
    const row = d as Record<string, unknown>;
    const label = String(row['label'] ?? '').toLowerCase();
    const code = String(row['algorithm_code'] ?? '');
    if (label !== 'smoking' && label !== 'cigarette' && code !== 'smoking' && code !== 'smoking_identity') {
      continue;
    }
    const name = String(row['matched_user'] ?? row['identity'] ?? '').trim();
    if (name) names.push(name);
  }
  return [...new Set(names)].join(', ');
}

/** Secondary line under title (algorithm code when labels are shown). */
export function eventListSecondaryHint(event: EventResponse): string | null {
  const labels = eventDetectionLabels(event.payload);
  if (labels.length && event.event_type !== 'face_recognition') {
    return humanizeEventType(event.event_type);
  }
  return null;
}

/** Human-readable pipeline label — prefers API ``pipeline_label``. */
export function eventPipelineLabel(event: EventResponse): string {
  const fromApi = event.pipeline_label?.trim();
  if (fromApi) return fromApi;
  if (event.pipeline_id?.trim()) return `${event.pipeline_id.slice(0, 8)}…`;
  return '—';
}

/** Human-readable camera label — prefers API ``camera_name``. */
export function eventCameraLabel(event: EventResponse): string | null {
  const name = event.camera_name?.trim();
  if (name) return name;
  if (event.camera_id?.trim()) return `${event.camera_id.slice(0, 8)}…`;
  return null;
}

/** Confidence as 0–100 for UI, or null when missing. */
export function eventConfidencePercent(confidence: number | null | undefined): number | null {
  if (confidence == null || !Number.isFinite(confidence)) return null;
  return confidence <= 1 ? confidence * 100 : confidence;
}

/** Accent color token for a confidence percentage. */
export function eventConfidenceColor(confidence: number | null | undefined): string {
  const pct = eventConfidencePercent(confidence);
  if (pct == null) return 'var(--text-muted)';
  if (pct >= 80) return 'var(--accent-green)';
  if (pct >= 50) return 'var(--accent-orange)';
  return 'var(--accent-red)';
}

/** Relative created_at label (just now / Nm ago / locale datetime). */
export function eventRelativeTime(translate: TranslateService, iso: string): string {
  const ts = new Date(iso).getTime();
  if (!Number.isFinite(ts)) return '—';
  const sec = Math.floor((Date.now() - ts) / 1000);
  if (sec < 60) return translate.instant('EVENTS.TIME_JUST_NOW');
  if (sec < 3600) {
    return translate.instant('EVENTS.TIME_MINUTES_AGO', { n: Math.floor(sec / 60) });
  }
  if (sec < 86400) {
    return translate.instant('EVENTS.TIME_HOURS_AGO', { n: Math.floor(sec / 3600) });
  }
  return new Date(iso).toLocaleString();
}

/** Number of unique detection labels in payload. */
export function eventDetectionCount(event: EventResponse): number {
  return eventDetectionLabels(event.payload).length;
}

/** Display name for a raw detection label (chart / aggregates). */
export function humanizeDetectionLabel(label: string): string {
  const s = (label ?? '').trim();
  if (!s) return '—';
  if (s === 'face') return 'Face';
  return s.replace(/_/g, ' ');
}

/** Localized detection label — uses ``DETECTION_LABELS.*`` when present. */
export function translateDetectionLabel(translate: TranslateService, label: string): string {
  const raw = (label ?? '').trim();
  if (!raw) return '—';
  const key = `DETECTION_LABELS.${raw}`;
  const t = translate.instant(key);
  return t !== key ? t : humanizeDetectionLabel(raw);
}

function humanizeEventType(code: string): string {
  const t = (code ?? '').trim();
  if (!t) return '—';
  return t.replace(/_/g, ' ');
}
