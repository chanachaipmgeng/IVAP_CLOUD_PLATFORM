import { FormBuilder } from '@angular/forms';
import { newCascadeRow } from './pipeline-dialog-form.util';
import { buildPipelineAiConfig } from './pipeline-dialog-save.mapper';

describe('buildPipelineAiConfig', () => {
  const baseRaw = {
    name: 'Line A',
    camera_id: 'cam-1',
    model_id: 'model-1',
    confidence_threshold: 0.6,
    target_fps: 12,
    ai_fps: 6,
    face_alert_mode: 'all',
    event_threshold: 0.5,
    face_threshold: 0.6,
    event_cooldown_seconds: 30,
    roi_enabled: false,
    roi_kind: 'rect',
    roi_x: 0,
    roi_y: 0,
    roi_w: 1,
    roi_h: 1,
    schedule_enabled: false,
    event_label_mode: 'any',
    event_labels_text: '',
    record_snapshot: true,
    record_clip: true,
    clip_pre_seconds: 3,
    clip_post_seconds: 3,
    clip_fps: 10,
    notify_enabled: true,
    notify_for_event_types_text: '',
    notify_ch_line: true,
    notify_ch_webhook: true,
    notify_ch_email: true,
    notify_ch_telegram: true,
    notify_ch_discord: true,
    alert_sound: '',
    motion_skip_inference: false,
    motion_skip_threshold: 4,
    stream_jpeg_quality: 72,
    nms_threshold: 0.45,
  };

  it('maps cascade rows into ai_config.models', () => {
    const { aiConfig, validationErrorKey } = buildPipelineAiConfig({
      existingCfg: {},
      raw: baseRaw,
      cascadeRows: [
        {
          algorithm_code: 'ppe_core',
          model_type: 'yolov8',
          confidence: 0.55,
          model_path: '',
          interval_frames: '',
          model_event_threshold: '',
          condition: '',
          crop_from_previous: false,
        },
      ],
      annotationRows: [],
      roiPolygonPoints: [],
    });
    expect(validationErrorKey).toBeUndefined();
    expect(aiConfig['models']).toEqual([
      {
        algorithm_code: 'ppe_core',
        model_type: 'yolov8',
        confidence: 0.55,
      },
    ]);
    expect(aiConfig['bbox_overlay']).toBe(true);
    expect(aiConfig['notify']).toEqual({ enabled: true });
  });

  it('keeps plugin config and tracker on cascade rows', () => {
    const { aiConfig } = buildPipelineAiConfig({
      existingCfg: {},
      raw: baseRaw,
      cascadeRows: [
        {
          algorithm_code: 'person_detection',
          model_type: 'yolov8',
          confidence: 0.45,
          model_path: '',
          interval_frames: '',
          model_event_threshold: '',
          condition: '',
          crop_from_previous: false,
          tracker: 'bytetrack',
          plugin_config: {},
        },
        {
          algorithm_code: 'people_counting',
          model_type: 'custom_logic',
          confidence: 0.5,
          model_path: '',
          interval_frames: '',
          model_event_threshold: '',
          condition: '',
          crop_from_previous: false,
          tracker: '',
          plugin_config: { line: [[10, 20], [30, 40]], labels: ['person'] },
        },
      ],
      annotationRows: [],
      roiPolygonPoints: [],
    });
    expect(aiConfig['models']).toEqual([
      {
        algorithm_code: 'person_detection',
        model_type: 'yolov8',
        confidence: 0.45,
        tracker: 'bytetrack',
      },
      {
        algorithm_code: 'people_counting',
        model_type: 'custom_logic',
        confidence: 0.5,
        line: [[10, 20], [30, 40]],
        labels: ['person'],
      },
    ]);
  });

  it('keeps model settings that have no form control when an existing pipeline is saved', () => {
    const models = [
      {
        algorithm_code: 'person_detection',
        model_type: 'yolov8',
        confidence: 0.45,
        detection_labels: ['person', 'truck'],
      },
      {
        algorithm_code: 'human_vehicle_anticollision',
        model_type: 'custom_logic',
        confidence: 0.5,
        min_distance_pixels: 120,
        vehicle_labels: ['truck'],
      },
    ];
    const { aiConfig } = buildPipelineAiConfig({
      existingCfg: { models },
      raw: baseRaw,
      cascadeRows: models.map((m) => newCascadeRow(new FormBuilder(), m).getRawValue()),
      annotationRows: [],
      roiPolygonPoints: [],
    });
    expect(aiConfig['models']).toEqual(models);
  });

  it('returns validation error when polygon ROI has too few points', () => {
    const result = buildPipelineAiConfig({
      existingCfg: {},
      raw: { ...baseRaw, roi_enabled: true, roi_kind: 'polygon' },
      cascadeRows: [],
      annotationRows: [],
      roiPolygonPoints: [{ x: 0, y: 0 }],
    });
    expect(result.validationErrorKey).toBe('PIPELINES.DIALOG.ROI_POLYGON_TOO_FEW');
  });

  it('writes roi_rect when enabled with valid rect', () => {
    const { aiConfig } = buildPipelineAiConfig({
      existingCfg: {},
      raw: {
        ...baseRaw,
        roi_enabled: true,
        roi_kind: 'rect',
        roi_x: 0.1,
        roi_y: 0.2,
        roi_w: 0.3,
        roi_h: 0.4,
      },
      cascadeRows: [],
      annotationRows: [],
      roiPolygonPoints: [],
    });
    expect(aiConfig['roi_rect']).toEqual({ x: 0.1, y: 0.2, w: 0.3, h: 0.4 });
    expect(aiConfig['roi_polygon']).toBeUndefined();
  });

  it('requires labels when event_label_mode is include', () => {
    const result = buildPipelineAiConfig({
      existingCfg: {},
      raw: {
        ...baseRaw,
        event_label_mode: 'include',
        event_labels_text: '   ',
      },
      cascadeRows: [],
      annotationRows: [],
      roiPolygonPoints: [],
    });
    expect(result.validationErrorKey).toBe('PIPELINES.DIALOG.ERR_EVENT_LABELS_REQUIRED');
  });
});
