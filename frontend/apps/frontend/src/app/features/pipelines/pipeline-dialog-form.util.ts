import {
  AbstractControl,
  FormArray,
  FormBuilder,
  FormGroup,
  ValidationErrors,
  Validators,
} from '@angular/forms';
import { DateTime } from 'luxon';
import { PipelineResponse } from '@app/core/models';
import { DecisionFlowInput } from './decision-flow.component';

/** Dialog data: existing pipeline row, or wrapped payload for ROI shortcut / preselected camera. */
export type PipelineDialogData =
  | PipelineResponse
  | null
  | {
      pipeline: PipelineResponse | null;
      focusRoi?: boolean;
      defaultCameraId?: string | null;
      /** Phase 2.5 — pre-seed a cascade row when opening "Apply to pipeline". */
      prefillAlgorithmCode?: string | null;
    };

export function normalizePipelineDialogData(raw: PipelineDialogData): {
  data: PipelineResponse | null;
  focusRoiAfterOpen: boolean;
  defaultCameraIdForCreate: string | null;
  prefillAlgorithmCode: string | null;
} {
  if (raw != null && typeof raw === 'object' && 'pipeline' in raw) {
    const o = raw as {
      pipeline: PipelineResponse | null;
      focusRoi?: boolean;
      defaultCameraId?: string | null;
      prefillAlgorithmCode?: string | null;
    };
    return {
      data: o.pipeline ?? null,
      focusRoiAfterOpen: !!o.focusRoi,
      defaultCameraIdForCreate: o.defaultCameraId?.trim() || null,
      prefillAlgorithmCode: o.prefillAlgorithmCode?.trim() || null,
    };
  }
  return {
    data: raw as PipelineResponse | null,
    focusRoiAfterOpen: false,
    prefillAlgorithmCode: null,
    defaultCameraIdForCreate: null,
  };
}

/** Parse normalized ROI scalar from control; empty → NaN (matches save() Number coercion). */
export function parseRoiScalar(ctrl: AbstractControl | null): number {
  if (!ctrl) return Number.NaN;
  const v = ctrl.value;
  if (v === '' || v === null || v === undefined) return Number.NaN;
  if (typeof v === 'number') return v;
  const n = Number(String(v).trim().replace(',', '.'));
  return n;
}

/**
 * Cross-field ROI rectangle rules aligned with ``validate_pipeline_ai_config`` / ``_validate_roi_config``:
 * when ROI is on and shape is rect, x,y,w,h must be numbers in [0,1], w and h strictly positive,
 * and x+w ≤ 1, y+h ≤ 1 (same epsilon spirit as API).
 */
export function advancedRoiRectCrossValidator(group: AbstractControl): ValidationErrors | null {
  const g = group as FormGroup;
  if (!g.get('roi_enabled')?.value || g.get('roi_kind')?.value !== 'rect') {
    return null;
  }
  const x = parseRoiScalar(g.get('roi_x'));
  const y = parseRoiScalar(g.get('roi_y'));
  const w = parseRoiScalar(g.get('roi_w'));
  const h = parseRoiScalar(g.get('roi_h'));
  if ([x, y, w, h].some((n) => Number.isNaN(n))) {
    return { roiRectNan: true };
  }
  const eps = 1e-9;
  if (x < -eps || x > 1 + eps || y < -eps || y > 1 + eps || w < -eps || w > 1 + eps || h < -eps || h > 1 + eps) {
    return { roiRectComponentRange: true };
  }
  if (w <= 0 || h <= 0) {
    return { roiRectSize: true };
  }
  if (x + w > 1 + 1e-6 || y + h > 1 + 1e-6) {
    return { roiRectOverflow: true };
  }
  return null;
}

export interface RoiNormRect {
  x: number;
  y: number;
  w: number;
  h: number;
}

export type RoiRectHandle = 'nw' | 'ne' | 'sw' | 'se' | 'n' | 's' | 'e' | 'w' | 'body';

export const ROI_RECT_MIN = 0.02;
export const ROI_HANDLE_PX = 8;

export function clampNormRect(r: RoiNormRect, minSize = ROI_RECT_MIN): RoiNormRect {
  let { x, y, w, h } = r;
  w = Math.max(w, minSize);
  h = Math.max(h, minSize);
  x = Math.min(Math.max(0, x), 1 - w);
  y = Math.min(Math.max(0, y), 1 - h);
  if (x + w > 1) w = 1 - x;
  if (y + h > 1) h = 1 - y;
  return { x, y, w, h };
}

export function roundNorm(n: number): number {
  return Math.round(n * 10000) / 10000;
}

/** Split like backend: newlines or commas, max 50, trim. */
export function parseEventLabelsText(s: string): string[] {
  return s
    .split(/[\n,]+/)
    .map((t) => t.trim())
    .filter(Boolean)
    .slice(0, 50);
}

export function parseEventTypesText(s: string): string[] {
  return s
    .split(/[\n,]+/)
    .map((t) => t.trim())
    .filter(Boolean)
    .slice(0, 50);
}

export function parseTimeConfig(timeStr: string): DateTime {
  const parts = (timeStr || '00:00').split(':');
  const h = Number(parts[0]) || 0;
  const m = Number(parts[1]) || 0;
  return DateTime.now().set({ hour: h, minute: m, second: 0, millisecond: 0 });
}

export function formatTimeConfig(val: unknown): string {
  if (!val) return '00:00';
  if (DateTime.isDateTime(val)) {
    return val.toFormat('HH:mm');
  }
  if (val instanceof Date) {
    const h = val.getHours().toString().padStart(2, '0');
    const m = val.getMinutes().toString().padStart(2, '0');
    return `${h}:${m}`;
  }
  return String(val);
}

export function cfgSchedule(cfg: Record<string, unknown>, key: string, fallback: unknown): unknown {
  const s = cfg['schedule'] as Record<string, unknown> | undefined;
  if (s && s[key] !== undefined) return s[key];
  return fallback;
}

export function loadInitialPolygon(cfg: Record<string, unknown>): { x: number; y: number }[] {
  const p = cfg['roi_polygon'];
  if (!Array.isArray(p)) return [];
  const out: { x: number; y: number }[] = [];
  for (const item of p) {
    if (item && typeof item === 'object') {
      const o = item as Record<string, unknown>;
      const x = Number(o['x']);
      const y = Number(o['y']);
      if (!Number.isNaN(x) && !Number.isNaN(y)) {
        out.push({ x, y });
      }
    }
  }
  return out;
}

export function hasRoiRect(cfg: Record<string, unknown>): boolean {
  const r = cfg['roi_rect'];
  return r != null && typeof r === 'object';
}

export function hasAnyRoi(cfg: Record<string, unknown>): boolean {
  return loadInitialPolygon(cfg).length >= 3 || hasRoiRect(cfg);
}

export function initialRoiKind(cfg: Record<string, unknown>): 'rect' | 'polygon' {
  return loadInitialPolygon(cfg).length >= 3 ? 'polygon' : 'rect';
}

export function roiRectVal(cfg: Record<string, unknown>, key: string, fallback: number): number {
  const r = cfg['roi_rect'] as Record<string, unknown> | undefined;
  if (r && typeof r[key] === 'number') return Number(r[key]);
  if (r && r[key] != null && !Number.isNaN(Number(r[key]))) return Number(r[key]);
  return fallback;
}

export function initialEventLabelMode(cfg: Record<string, unknown>): 'any' | 'include' | 'exclude' {
  const m = String(cfg['event_label_mode'] ?? 'any').toLowerCase();
  if (m === 'include' || m === 'exclude' || m === 'any') {
    return m;
  }
  return 'any';
}

export function eventLabelsTextFromCfg(cfg: Record<string, unknown>): string {
  const raw = cfg['event_labels'];
  if (!Array.isArray(raw)) return '';
  return raw
    .map((s) => String(s).trim())
    .filter(Boolean)
    .join('\n');
}

export function clipNumFromCfg(cfg: Record<string, unknown>, key: string, fallback: number): number {
  const v = cfg[key];
  if (v === null || v === undefined || v === '') return fallback;
  const n = Number(v);
  return Number.isFinite(n) ? n : fallback;
}

export function eventMediaFlag(
  cfg: Record<string, unknown>,
  k: 'record_snapshot' | 'record_clip',
  whenMissing: boolean,
): boolean {
  const em = cfg['event_media'] as Record<string, unknown> | undefined;
  if (!em || typeof em !== 'object' || em[k] === undefined) {
    return whenMissing;
  }
  return em[k] !== false;
}

export function initialNotifyEnabled(cfg: Record<string, unknown>): boolean {
  const n = cfg['notify'] as { enabled?: boolean } | null | undefined;
  if (n == null) return true;
  return n.enabled !== false;
}

export function initialNotifyForEventTypesText(cfg: Record<string, unknown>): string {
  const n = cfg['notify'] as { for_event_types?: string[] } | null | undefined;
  const t = n?.['for_event_types'];
  if (!Array.isArray(t) || t.length === 0) {
    return '';
  }
  return t.map((x) => String(x).trim()).filter(Boolean).join('\n');
}

export function initialNotifyChannel(
  cfg: Record<string, unknown>,
  ch: 'line' | 'webhook' | 'email' | 'telegram' | 'discord',
): boolean {
  const n = cfg['notify'] as { channel_subset?: string[] } | null | undefined;
  if (!n || n['channel_subset'] === undefined) {
    return true;
  }
  const cs = n['channel_subset'] as string[];
  if (!Array.isArray(cs) || cs.length === 0) {
    return false;
  }
  return cs
    .map((c) => String(c).toLowerCase().trim())
    .includes(ch);
}

/** Pipeline sound override default: ai_config.alert_sound.default ('' = inherit tenant). */
export function initialAlertSound(cfg: Record<string, unknown>): string {
  const a = cfg['alert_sound'] as { default?: unknown } | null | undefined;
  const v = a && typeof a === 'object' ? a['default'] : undefined;
  return typeof v === 'string' ? v : '';
}

export function buildDecisionFlowSnapshot(
  streamGroup: FormGroup,
  cascadeRows: FormArray<FormGroup>,
  advancedGroup: FormGroup,
): DecisionFlowInput {
  const s = streamGroup.value;
  const a = advancedGroup.value;
  const cascade: DecisionFlowInput['cascade'] = [];
  for (let i = 0; i < cascadeRows.length; i++) {
    const row = cascadeRows.at(i).value as Record<string, unknown>;
    cascade.push({
      code: String(row['algorithm_code'] || row['model_id'] || `step-${i + 1}`),
      type: String(row['model_type'] || ''),
      confidence:
        row['confidence'] != null && !Number.isNaN(Number(row['confidence']))
          ? Number(row['confidence'])
          : null,
      eventThreshold:
        row['model_event_threshold'] != null && !Number.isNaN(Number(row['model_event_threshold']))
          ? Number(row['model_event_threshold'])
          : null,
    });
  }
  const labelsRaw = String((a as Record<string, unknown>)['event_labels_text'] ?? '').trim();
  const labels = labelsRaw
    ? labelsRaw
        .split(/[,\n]/)
        .map((s) => s.trim())
        .filter(Boolean)
    : [];
  return {
    inferenceConfidence: Number(s.confidence_threshold ?? 0.5),
    eventThreshold: Number((a as Record<string, unknown>)['event_threshold'] ?? 0.5),
    faceThreshold:
      (a as Record<string, unknown>)['face_threshold'] != null
        ? Number((a as Record<string, unknown>)['face_threshold'])
        : undefined,
    cascade,
    eventLabelMode:
      ((a as Record<string, unknown>)['event_label_mode'] as 'any' | 'include' | 'exclude') ??
      'any',
    eventLabels: labels,
    notifyEnabled: Boolean((a as Record<string, unknown>)['notify_enabled']),
  };
}

export function optionalRange01(control: AbstractControl): ValidationErrors | null {
  const v = control.value;
  if (v === '' || v === null || v === undefined) return null;
  const n = Number(v);
  if (Number.isNaN(n) || n <= 0 || n > 1) return { optionalRange01: true };
  return null;
}

export function fmtCropLabels(m?: Record<string, unknown>): string {
  const t = m?.['crop_target_labels'];
  if (Array.isArray(t)) {
    return t.map((x) => String(x).trim()).filter(Boolean).join(', ') || 'person';
  }
  return 'person';
}

export function newCascadeRow(fb: FormBuilder, m?: Record<string, unknown>): FormGroup {
  const et = m?.['event_threshold'];
  const cropFb = m?.['crop_fallback'] === 'skip_step' ? 'skip_step' : 'full_frame';
  return fb.group({
    algorithm_code: [String(m?.['algorithm_code'] ?? '').trim(), Validators.required],
    model_type: [String(m?.['model_type'] ?? 'yolov8'), Validators.required],
    model_path: [String(m?.['model_path'] ?? '')],
    confidence: [
      m?.['confidence'] != null ? Number(m['confidence']) : 0.5,
      [Validators.min(0.01), Validators.max(1)],
    ],
    model_event_threshold: [et != null && et !== '' ? Number(et) : '', [optionalRange01]],
    interval_frames: [m?.['interval_frames'] != null ? Number(m['interval_frames']) : ''],
    condition: [String(m?.['condition'] ?? '')],
    crop_from_previous: [m?.['crop_from_previous'] === true],
    crop_padding: [m?.['crop_padding'] != null ? Number(m['crop_padding']) : 0.08],
    crop_target_labels: [fmtCropLabels(m)],
    crop_source_algorithm_code: [String(m?.['crop_source_algorithm_code'] ?? '')],
    crop_fallback: [cropFb],
    tracker: [String(m?.['tracker'] ?? '')],
    plugin_config: [pluginConfigFromModel(m)],
  });
}

/** Model keys with their own form control; everything else travels in ``plugin_config``. */
const CASCADE_FORM_KEYS = new Set([
  'algorithm_code',
  'model_type',
  'model_path',
  'confidence',
  'event_threshold',
  'interval_frames',
  'condition',
  'crop_from_previous',
  'crop_padding',
  'crop_target_labels',
  'crop_source_algorithm_code',
  'crop_fallback',
  'tracker',
]);

/** Settings without a form control (rule options, ``detection_labels``), kept so saving does not drop them. */
export function pluginConfigFromModel(m?: Record<string, unknown>): Record<string, unknown> {
  return Object.fromEntries(
    Object.entries(m ?? {}).filter(([key, value]) => !CASCADE_FORM_KEYS.has(key) && value !== undefined),
  );
}

export function newAnnotationRow(
  fb: FormBuilder,
  m?: {
    map: 'by_label' | 'by_code';
    key: string;
    b: number;
    g: number;
    r: number;
    label: string;
  },
): FormGroup {
  return fb.group({
    map: [m?.map === 'by_code' ? 'by_code' : 'by_label', Validators.required],
    key: [m?.key ?? ''],
    b: [m?.b ?? 0, [Validators.min(0), Validators.max(255)]],
    g: [m?.g ?? 0, [Validators.min(0), Validators.max(255)]],
    r: [m?.r ?? 255, [Validators.min(0), Validators.max(255)]],
    displayLabel: [m?.label ?? ''],
  });
}

function pushAnnotationFromStyle(
  fb: FormBuilder,
  annotationMapRows: FormArray<FormGroup>,
  map: 'by_label' | 'by_code',
  key: string,
  v: unknown,
): void {
  if (!v || typeof v !== 'object') {
    return;
  }
  const o = v as { bgr?: number[]; label?: string | null };
  const bgr = o.bgr;
  const b = bgr && bgr.length > 0 ? Math.round(Number(bgr[0])) : 0;
  const g0 = bgr && bgr.length > 1 ? Math.round(Number(bgr[1])) : 0;
  const r0 = bgr && bgr.length > 2 ? Math.round(Number(bgr[2])) : 255;
  annotationMapRows.push(
    newAnnotationRow(fb, {
      map: map === 'by_code' ? 'by_code' : 'by_label',
      key,
      b,
      g: g0,
      r: r0,
      label: o.label != null && o.label !== '' ? String(o.label) : '',
    }),
  );
}

export function loadAnnotationRowsInto(
  fb: FormBuilder,
  annotationMapRows: FormArray<FormGroup>,
  cfg: Record<string, unknown>,
): void {
  const a = cfg['annotation_style'] as Record<string, unknown> | undefined;
  if (!a || typeof a !== 'object') {
    annotationMapRows.push(newAnnotationRow(fb));
    return;
  }
  const bl = a['by_label'] as Record<string, unknown> | undefined;
  const ba = a['by_algorithm_code'] as Record<string, unknown> | undefined;
  if (bl && typeof bl === 'object') {
    for (const [key, v] of Object.entries(bl)) {
      pushAnnotationFromStyle(fb, annotationMapRows, 'by_label', key, v);
    }
  }
  if (ba && typeof ba === 'object') {
    for (const [key, v] of Object.entries(ba)) {
      pushAnnotationFromStyle(fb, annotationMapRows, 'by_code', key, v);
    }
  }
  if (annotationMapRows.length === 0) {
    annotationMapRows.push(newAnnotationRow(fb));
  }
}

export function createPipelineDialogForm(
  fb: FormBuilder,
  data: PipelineResponse | null,
  cfg: Record<string, unknown>,
): FormGroup {
  return fb.group({
    stream: fb.group({
      name: [data?.name ?? ''],
      camera_id: [data?.camera_id ?? ''],
      model_id: [data?.model_id ?? ''],
      confidence_threshold: [Number(cfg['confidence_threshold']) || 0.5],
      target_fps: [Number(cfg['target_fps']) || 12],
      ai_fps: [Number(cfg['ai_fps']) || 6],
    }),
    detection: fb.group({
      cascadeRows: fb.array<FormGroup>([]),
    }),
    advanced: fb.group(
      {
        face_alert_mode: [
          (['all', 'unknown_only', 'known_only'].includes(String(cfg['face_alert_mode']))
            ? String(cfg['face_alert_mode'])
            : 'all') as 'all' | 'unknown_only' | 'known_only',
        ],
        event_threshold: [cfg['event_threshold'] != null ? Number(cfg['event_threshold']) : 0.5],
        face_threshold: [cfg['face_threshold'] != null ? Number(cfg['face_threshold']) : 0.6],
        event_cooldown_seconds: [
          cfg['event_cooldown_seconds'] != null ? Number(cfg['event_cooldown_seconds']) : 30,
        ],
        event_label_mode: [initialEventLabelMode(cfg)],
        event_labels_text: [eventLabelsTextFromCfg(cfg)],
        record_snapshot: [eventMediaFlag(cfg, 'record_snapshot', true)],
        record_clip: [eventMediaFlag(cfg, 'record_clip', true)],
        clip_pre_seconds: [clipNumFromCfg(cfg, 'clip_pre_seconds', 3)],
        clip_post_seconds: [clipNumFromCfg(cfg, 'clip_post_seconds', 3)],
        clip_fps: [clipNumFromCfg(cfg, 'clip_fps', 10)],
        notify_enabled: [initialNotifyEnabled(cfg)],
        notify_for_event_types_text: [initialNotifyForEventTypesText(cfg)],
        notify_ch_line: [initialNotifyChannel(cfg, 'line')],
        notify_ch_webhook: [initialNotifyChannel(cfg, 'webhook')],
        notify_ch_email: [initialNotifyChannel(cfg, 'email')],
        notify_ch_telegram: [initialNotifyChannel(cfg, 'telegram')],
        notify_ch_discord: [initialNotifyChannel(cfg, 'discord')],
        alert_sound: [initialAlertSound(cfg)],
        annotationMapRows: fb.array<FormGroup>([]),
        roi_enabled: [hasAnyRoi(cfg)],
        roi_kind: [initialRoiKind(cfg)],
        roi_x: [roiRectVal(cfg, 'x', 0)],
        roi_y: [roiRectVal(cfg, 'y', 0)],
        roi_w: [roiRectVal(cfg, 'w', 1)],
        roi_h: [roiRectVal(cfg, 'h', 1)],
        schedule_enabled: [cfgSchedule(cfg, 'enabled', false)],
        schedule_days: [cfgSchedule(cfg, 'days', ['Mon', 'Tue', 'Wed', 'Thu', 'Fri'])],
        schedule_time_start: [parseTimeConfig(String(cfgSchedule(cfg, 'time_start', '00:00')))],
        schedule_time_end: [parseTimeConfig(String(cfgSchedule(cfg, 'time_end', '23:59')))],
        motion_skip_inference: [!!cfg['motion_skip_inference']],
        motion_skip_threshold: [
          cfg['motion_skip_threshold'] != null ? Number(cfg['motion_skip_threshold']) : 4,
        ],
        stream_jpeg_quality: [
          cfg['stream_jpeg_quality'] != null ? Number(cfg['stream_jpeg_quality']) : 72,
        ],
        nms_threshold: [cfg['nms_threshold'] != null ? Number(cfg['nms_threshold']) : 0.45],
      },
      { validators: [advancedRoiRectCrossValidator] },
    ),
  });
}

/** Namespace alias for cfg readers — same functions as top-level exports. */
export const PipelineDialogCfgHelpers = {
  cfgSchedule,
  loadInitialPolygon,
  hasRoiRect,
  hasAnyRoi,
  initialRoiKind,
  roiRectVal,
  initialEventLabelMode,
  eventLabelsTextFromCfg,
  clipNumFromCfg,
  eventMediaFlag,
  initialNotifyEnabled,
  initialNotifyForEventTypesText,
  initialNotifyChannel,
  initialAlertSound,
} as const;
