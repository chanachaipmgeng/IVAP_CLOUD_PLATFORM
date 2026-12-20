import {
  formatTimeConfig,
  parseEventLabelsText,
  parseEventTypesText,
} from './pipeline-dialog-form.util';

export interface BuildAiConfigInput {
  /** Existing ``ai_config`` from the pipeline row (spread as save base). */
  existingCfg: Record<string, unknown>;
  /** Merged ``stream`` + ``advanced`` form raw values. */
  raw: Record<string, unknown>;
  /** Cascade row values from ``detection.cascadeRows`` FormArray. */
  cascadeRows: Record<string, unknown>[];
  /** Annotation map row values from ``advanced.annotationMapRows`` FormArray. */
  annotationRows: {
    map: string;
    key: string;
    b: string | number;
    g: string | number;
    r: string | number;
    displayLabel: string;
  }[];
  /** Normalized polygon vertices (0–1) when ROI kind is polygon. */
  roiPolygonPoints: { x: number; y: number }[];
}

export interface BuildAiConfigResult {
  aiConfig: Record<string, unknown>;
  validationErrorKey?: string;
}

export function buildPipelineAiConfig(input: BuildAiConfigInput): BuildAiConfigResult {
  const { existingCfg, raw, cascadeRows, annotationRows, roiPolygonPoints } = input;
  const base: Record<string, unknown> = { ...existingCfg };

  const modelsPayload = cascadeRows
    .filter((r) => String(r['algorithm_code'] ?? '').trim())
    .map((r) => {
      const obj: Record<string, unknown> = {
        algorithm_code: String(r['algorithm_code']).trim(),
        model_type: String(r['model_type'] ?? 'yolov8'),
        confidence: Number(r['confidence'] ?? 0.5),
      };
      const mp = r['model_path'];
      if (mp !== null && mp !== undefined && String(mp).trim() !== '') {
        obj['model_path'] = String(mp).trim();
      }
      const iv = r['interval_frames'];
      if (iv !== '' && iv !== null && iv !== undefined) {
        const n = Math.round(Number(iv));
        if (n > 0) obj['interval_frames'] = n;
      }
      const met = r['model_event_threshold'];
      if (met !== '' && met !== null && met !== undefined) {
        const n = Number(met);
        if (!Number.isNaN(n)) obj['event_threshold'] = n;
      }
      const cond = r['condition'];
      if (cond !== null && cond !== undefined && String(cond).trim() !== '') {
        obj['condition'] = String(cond).trim();
      }
      const tracker = String(r['tracker'] ?? '').trim();
      if (tracker) obj['tracker'] = tracker;
      const plugin = r['plugin_config'];
      if (plugin && typeof plugin === 'object' && !Array.isArray(plugin)) {
        for (const [key, value] of Object.entries(plugin as Record<string, unknown>)) {
          if (value !== undefined) obj[key] = value;
        }
      }
      if (r['crop_from_previous'] === true) {
        obj['crop_from_previous'] = true;
        const pad = Number(r['crop_padding'] ?? 0.08);
        if (!Number.isNaN(pad)) obj['crop_padding'] = pad;
        const labs = String(r['crop_target_labels'] ?? 'person')
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean);
        if (labs.length) obj['crop_target_labels'] = labs;
        const srcAlg = String(r['crop_source_algorithm_code'] ?? '').trim();
        if (srcAlg) obj['crop_source_algorithm_code'] = srcAlg;
        obj['crop_fallback'] = r['crop_fallback'] === 'skip_step' ? 'skip_step' : 'full_frame';
      }
      return obj;
    });

  if (modelsPayload.length) {
    base['models'] = modelsPayload;
  } else {
    delete base['models'];
  }

  delete base['roi_rect'];
  delete base['roi_polygon'];
  if (raw['roi_enabled']) {
    if (raw['roi_kind'] === 'polygon') {
      if (roiPolygonPoints.length < 3) {
        return {
          aiConfig: {},
          validationErrorKey: 'PIPELINES.DIALOG.ROI_POLYGON_TOO_FEW',
        };
      }
      base['roi_polygon'] = roiPolygonPoints.map((p) => ({ x: p.x, y: p.y }));
    } else {
      const x = Number(raw['roi_x']);
      const y = Number(raw['roi_y']);
      const w = Number(raw['roi_w']);
      const h = Number(raw['roi_h']);
      if ([x, y, w, h].every((n) => !Number.isNaN(n)) && w > 0 && h > 0 && x + w <= 1.0001 && y + h <= 1.0001) {
        base['roi_rect'] = { x, y, w, h };
      }
    }
  }

  if (raw['schedule_enabled'] !== null && raw['schedule_enabled'] !== undefined) {
    if (raw['schedule_enabled']) {
      base['schedule'] = {
        enabled: true,
        days: raw['schedule_days'] || [],
        time_start: formatTimeConfig(raw['schedule_time_start']),
        time_end: formatTimeConfig(raw['schedule_time_end']),
      };
    } else {
      delete base['schedule'];
    }
  }

  delete base['event_label_mode'];
  delete base['event_labels'];
  const elMode = String(raw['event_label_mode'] ?? 'any').toLowerCase();
  if (elMode === 'include' || elMode === 'exclude') {
    const labels = parseEventLabelsText(String(raw['event_labels_text'] ?? ''));
    if (!labels.length) {
      return {
        aiConfig: {},
        validationErrorKey: 'PIPELINES.DIALOG.ERR_EVENT_LABELS_REQUIRED',
      };
    }
    base['event_label_mode'] = elMode;
    base['event_labels'] = labels;
  }

  delete base['event_media'];
  base['event_media'] = {
    record_snapshot: !!raw['record_snapshot'],
    record_clip: !!raw['record_clip'],
  };

  base['bbox_overlay'] = true;

  delete base['notify'];
  if (!raw['notify_enabled']) {
    base['notify'] = { enabled: false };
  } else {
    const nbuild: Record<string, unknown> = { enabled: true };
    const ets = parseEventTypesText(String(raw['notify_for_event_types_text'] ?? ''));
    if (ets.length) {
      nbuild['for_event_types'] = ets;
    }
    const chAll = ['line', 'webhook', 'email', 'telegram', 'discord'] as const;
    const chSel = chAll.filter((c) => raw['notify_ch_' + c] === true);
    if (chSel.length < chAll.length) {
      nbuild['channel_subset'] = chSel;
    }
    base['notify'] = nbuild;
  }

  delete base['annotation_style'];
  const byAl: Record<string, { bgr: number[]; label?: string }> = {};
  const byAc: Record<string, { bgr: number[]; label?: string }> = {};
  for (const gr of annotationRows) {
    const keyTrim = (gr['key'] ?? '').toString().trim();
    if (!keyTrim) {
      continue;
    }
    const b = Math.max(0, Math.min(255, Math.round(Number(gr['b']) || 0)));
    const g0 = Math.max(0, Math.min(255, Math.round(Number(gr['g']) || 0)));
    const r0 = Math.max(0, Math.min(255, Math.round(Number(gr['r']) || 0)));
    const o: { bgr: number[]; label?: string } = { bgr: [b, g0, r0] };
    const dlab = (gr['displayLabel'] ?? '').toString().trim();
    if (dlab) {
      o['label'] = dlab;
    }
    if (gr['map'] === 'by_code') {
      byAc[keyTrim] = o;
    } else {
      byAl[keyTrim] = o;
    }
  }
  if (Object.keys(byAl).length > 0 || Object.keys(byAc).length > 0) {
    const ast: Record<string, unknown> = {};
    if (Object.keys(byAl).length) {
      ast['by_label'] = byAl;
    }
    if (Object.keys(byAc).length) {
      ast['by_algorithm_code'] = byAc;
    }
    base['annotation_style'] = ast;
  }

  const clipPre = Math.max(0, Math.min(120, Number(raw['clip_pre_seconds']) || 0));
  const clipPost = Math.max(0, Math.min(120, Number(raw['clip_post_seconds']) || 0));
  const clipFps = Math.max(1, Math.min(30, Math.round(Number(raw['clip_fps']) || 10)));

  const aiConfig: Record<string, unknown> = {
    ...base,
    confidence_threshold: raw['confidence_threshold'],
    target_fps: raw['target_fps'],
    ai_fps: raw['ai_fps'],
    face_alert_mode: raw['face_alert_mode'],
    event_threshold: raw['event_threshold'],
    face_threshold: raw['face_threshold'],
    event_cooldown_seconds: raw['event_cooldown_seconds'],
    clip_pre_seconds: clipPre,
    clip_post_seconds: clipPost,
    clip_fps: clipFps,
    motion_skip_inference: !!raw['motion_skip_inference'],
    motion_skip_threshold: Number(raw['motion_skip_threshold']),
    stream_jpeg_quality: Math.round(Number(raw['stream_jpeg_quality'])),
    nms_threshold: Number(raw['nms_threshold']),
  };

  const alertSound = String(raw['alert_sound'] ?? '').trim();
  if (alertSound) {
    aiConfig['alert_sound'] = { default: alertSound };
  }

  return { aiConfig };
}
