export interface DatasetCreate {
  name: string;
  description?: string;
  category?: string;
}

export interface DatasetResponse {
  id: string;
  company_id: string;
  name: string;
  description: string | null;
  category: string | null;
  image_count: number;
  storage_path: string | null;
  status: string;
  created_at: string;
  updated_at?: string | null;
  training_jobs_count?: number;
  active_training_jobs_count?: number;
  completed_training_jobs_count?: number;
  versions_count?: number;
  latest_version_label?: string | null;
}

export interface DatasetImageResponse {
  id: string;
  dataset_id: string;
  file_path: string;
  label: string | null;
  annotations: Record<string, unknown> | null;
  width: number | null;
  height: number | null;
  created_at: string;
}

export interface DatasetVersionResponse {
  id: string;
  dataset_id: string;
  version_label: string;
  storage_path: string;
  image_count: number;
  manifest: Record<string, unknown> | null;
  parent_version_id: string | null;
  created_by: string | null;
  created_at: string;
}

export interface DatasetClassesResponse {
  names: string[];
}

export interface DatasetDetailResponse extends DatasetResponse {
  images: DatasetImageResponse[];
}

export interface TrainingJobCreate {
  dataset_id: string;
  dataset_version_id?: string | null;
  base_model?: string;
  config?: Record<string, unknown>;
}

export interface TrainingJobResponse {
  id: string;
  company_id: string;
  dataset_id: string | null;
  dataset_name?: string | null;
  /** True when the source dataset was deleted but the job history remains. */
  dataset_removed?: boolean;
  dataset_version_id?: string | null;
  dataset_version_label?: string | null;
  class_list?: string[] | null;
  base_model: string;
  config: Record<string, unknown> | null;
  status: string;
  progress: number;
  result_model_path: string | null;
  metrics: Record<string, unknown> | null;
  started_at: string | null;
  completed_at: string | null;
  error_message: string | null;
  created_at: string;
  /** Present when API builds training job responses (checkpoint resume hint). */
  resume_available?: boolean;
}

export interface TrainingResultsSeries {
  name: string;
  key: string;
  values: (number | null)[];
}

export interface TrainingResultsCurve {
  epochs: number[];
  series: TrainingResultsSeries[];
}

export interface TrainingRunArtifactItem {
  name: string;
  kind: 'image' | 'data' | 'other' | string;
}

export interface TrainingRunArtifactsResponse {
  job_id: string;
  dataset_id: string;
  dataset_name: string;
  dataset_version_id?: string | null;
  dataset_version_label?: string | null;
  curve: TrainingResultsCurve | null;
  artifacts: TrainingRunArtifactItem[];
}

export interface PlaygroundDetection {
  label?: string;
  confidence?: number;
  bbox?: number[];
  matched_user?: string | null;
  matched_user_id?: string | null;
  similarity?: number;
  [key: string]: unknown;
}

export interface PlaygroundModelUsed {
  ai_model_id?: string | null;
  name: string;
  file_path?: string | null;
  model_type?: string | null;
  version?: string | null;
  is_default?: boolean;
}

export interface PlaygroundInputMeta {
  width?: number | null;
  height?: number | null;
  source_kind: string;
  file_size_bytes?: number | null;
  original_filename?: string | null;
  video_frame_count?: number | null;
  video_duration_sec?: number | null;
  video_frames_used?: number | null;
}

export interface PlaygroundMetricsPreview {
  evaluation_id?: string | null;
  mAP50?: number | null;
  mAP50_95?: number | null;
  precision?: number | null;
  recall?: number | null;
  completed_at?: string | null;
}

export interface PlaygroundResult {
  detections: PlaygroundDetection[];
  annotated_image_url: string | null;
  processing_time_ms: number;
  demo_mode?: boolean;
  demo_message?: string | null;
  job_id?: string | null;
  queue_wait_ms?: number | null;
  model_used?: PlaygroundModelUsed | null;
  input_meta?: PlaygroundInputMeta | null;
  metrics_preview?: PlaygroundMetricsPreview | null;
}

export interface PlaygroundStatus {
  playground_queue_length: number;
  inference_workers_online: number;
  active_playground_jobs: number;
  task_queue_length: number;
}

export interface PlaygroundHistoryItem {
  job_id: string;
  created_at: string;
  algorithm_code: string;
  source_kind: string;
  detection_count: number;
  processing_time_ms: number;
  queue_wait_ms?: number | null;
  model_name?: string | null;
  demo_mode?: boolean;
}

export interface PlaygroundHistoryResponse {
  items: PlaygroundHistoryItem[];
}

export interface ModelEvaluation {
  id: string;
  company_id: string;
  ai_model_id: string;
  training_job_id?: string | null;
  dataset_id?: string | null;
  dataset_version_id?: string | null;
  split: string;
  status: string;
  metrics?: Record<string, number | string | boolean> | null;
  per_class?: Record<string, { AP50?: number | null; AP50_95?: number | null; precision?: number | null; recall?: number | null; support?: number | null }> | null;
  class_names?: string[] | null;
  error_message?: string | null;
  completed_at?: string | null;
  created_at: string;
}

export interface ModelEvaluationList {
  items: ModelEvaluation[];
  total: number;
}

export interface ModelCompareSide {
  id: string;
  name: string;
  version?: string | null;
  model_type?: string | null;
  class_list?: string[] | null;
  evaluation?: ModelEvaluation | null;
}

export interface ModelCompareResponse {
  left: ModelCompareSide;
  right: ModelCompareSide;
}

export interface PlaygroundModelPreview {
  model_used: PlaygroundModelUsed;
  metrics_preview?: PlaygroundMetricsPreview | null;
}

// ── Phase 2.1: Annotation editor ─────────────────────────────────────────
export interface BBoxAnnotation {
  class_id: number;
  class_name?: string | null;
  bbox: [number, number, number, number]; // normalized [x, y, w, h]
  confidence?: number | null;
}

export interface AnnotationUpdateRequest {
  annotations: BBoxAnnotation[];
  width?: number | null;
  height?: number | null;
}

export interface AnnotationResponse {
  id: string;
  dataset_id: string;
  file_path: string;
  annotations: Record<string, unknown> | null;
  width: number | null;
  height: number | null;
}

// ── Phase 2.7: Dataset health ────────────────────────────────────────────
export interface DatasetClassCount {
  class_name: string;
  count: number;
}

export interface DatasetStatsResponse {
  total_images: number;
  labeled_images: number;
  unlabeled_images: number;
  class_distribution: DatasetClassCount[];
  train_count: number;
  val_count: number;
  test_count: number;
  warnings: string[];
}

// ── Phase 1.2: Model evaluations ─────────────────────────────────────────
export interface ModelEvaluationResponse {
  id: string;
  company_id: string;
  ai_model_id: string;
  training_job_id: string | null;
  dataset_id: string | null;
  dataset_version_id: string | null;
  split: string;
  status: string;
  metrics: Record<string, unknown> | null;
  per_class: Record<string, { AP50?: number | null; AP50_95?: number | null; precision?: number | null; recall?: number | null; support?: number | null }> | null;
  confusion_matrix: { matrix?: number[][] } | number[][] | null;
  class_names: { names?: string[] } | string[] | null;
  artifact_dir: string | null;
  notes: string | null;
  error_message: string | null;
  evaluator_user_id: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}

// ── Phase 1.3: Event feedback ────────────────────────────────────────────
export type EventVerdict =
  | 'true_positive'
  | 'false_positive'
  | 'true_negative'
  | 'false_negative'
  | 'needs_correction';

export interface EventFeedbackCreate {
  verdict: EventVerdict;
  corrected_labels?: { label: string; bbox: number[] }[];
  notes?: string;
}

export interface EventFeedbackResponse {
  id: string;
  company_id: string;
  event_id: string;
  reviewer_user_id: string | null;
  verdict: string;
  corrected_labels: { items?: { label: string; bbox: number[] }[] } | null;
  notes: string | null;
  sent_to_dataset_id: string | null;
  created_at: string;
}

// ── Phase 1.4: Drift alerts ──────────────────────────────────────────────
export interface DriftAlertResponse {
  id: string;
  company_id: string;
  pipeline_id: string | null;
  camera_id: string | null;
  ai_model_id: string | null;
  alert_type: string;
  metric: string | null;
  baseline_value: number | null;
  current_value: number | null;
  kl_divergence: number | null;
  severity: string;
  status: string;
  detail: Record<string, unknown> | null;
  created_at: string;
}

// ── Phase 3.8: Auto-label ────────────────────────────────────────────────
export interface AutoLabelJobResponse {
  job_id: string;
  status: string;
  queued: number;
}

// ── Phase 2.6: Save-to-dataset ───────────────────────────────────────────
export interface SaveToDatasetRequest {
  source_path: string;
  label?: string | null;
  suggested_annotations?: BBoxAnnotation[];
}

export interface SaveToDatasetResponse {
  dataset_id: string;
  image_id: string;
  file_path: string;
}
