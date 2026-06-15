/**
 * Phase 3.2 — Frontend ``model_type`` catalog.
 *
 * Used by the pipeline cascade row, AI model dialog, and Playground advanced
 * settings to render a ``mat-select`` of supported model architectures
 * without hard-coding the list in each component. Values are loaded once at
 * boot from ``GET /api/v1/model-types`` and cached in the
 * :class:`ModelTypeService` (in ``services/model-type.service.ts``); these
 * constants are the **fallback** if the API request fails.
 */
export interface ModelTypeOption {
  /** Canonical code (matches a descriptor in the worker registry). */
  code: string;
  /** UI label — already friendly; we don't translate model architectures. */
  label: string;
  /** File-extension hints for upload pickers. */
  file_extensions: string[];
  /** Sensible default values for the cascade row's ``ai_config``. */
  default_config: Record<string, unknown>;
  /** Whether the runtime supports native batching. */
  supports_batching: boolean;
  /** Short description shown in tooltips / help text. */
  description?: string | null;
  /** Every model_type string the API will accept for this descriptor. */
  aliases: string[];
}

/**
 * Built-in fallbacks shown when the GET /model-types call fails. Keep these
 * in sync with the descriptors declared in
 * ``backend/worker/adapters/*.py`` so the dropdowns are never empty.
 */
export const BUILTIN_MODEL_TYPES: readonly ModelTypeOption[] = [
  {
    code: 'yolov8',
    label: 'YOLOv8 — Object detection',
    file_extensions: ['.pt', '.onnx', '.engine'],
    default_config: { confidence_threshold: 0.5, nms_threshold: 0.45 },
    supports_batching: true,
    description: 'Ultralytics YOLOv8 single-stage detector (also used for pose / segmentation).',
    aliases: ['yolov8', 'yolo', 'object_detection'],
  },
  {
    code: 'yolov8_pose',
    label: 'YOLOv8 — Pose',
    file_extensions: ['.pt'],
    default_config: { confidence_threshold: 0.5 },
    supports_batching: true,
    description: 'YOLOv8 pose model (17-keypoint COCO topology).',
    aliases: ['yolov8_pose'],
  },
  {
    code: 'yolov8_seg',
    label: 'YOLOv8 — Segmentation',
    file_extensions: ['.pt'],
    default_config: { confidence_threshold: 0.5 },
    supports_batching: true,
    description: 'YOLOv8 instance segmentation model.',
    aliases: ['yolov8_seg'],
  },
  {
    code: 'insightface',
    label: 'InsightFace — Face recognition',
    file_extensions: ['.onnx', '.pt'],
    default_config: { det_size: [640, 640] },
    supports_batching: true,
    description: 'InsightFace face detector + 512-d ArcFace embedding.',
    aliases: ['insightface', 'face_recognition', 'face'],
  },
  {
    code: 'custom_logic',
    label: 'Custom logic',
    file_extensions: [],
    default_config: {},
    supports_batching: false,
    description: 'Post-processing only — operates on the previous step\'s detections.',
    aliases: ['custom_logic'],
  },
];
