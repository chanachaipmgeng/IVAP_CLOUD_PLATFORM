// ── Location ──

export interface LocationCreate {
  name: string;
  address?: string;
  company_id: string;
  latitude?: number | null;
  longitude?: number | null;
}

export interface LocationUpdate {
  name?: string;
  address?: string;
  is_active?: boolean;
  map_image_url?: string | null;
  latitude?: number | null;
  longitude?: number | null;
}

export interface LocationResponse {
  id: string;
  company_id: string;
  name: string;
  address: string | null;
  map_image_url?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

// ── Camera ──

export type CameraProtocol = 'rtsp' | 'rtmp' | 'http' | 'gb28181' | 'file';

export interface CameraCreate {
  name: string;
  stream_url: string;
  protocol?: CameraProtocol;
  description?: string;
  company_id: string;
  location_id?: string;
  map_pos_x?: number;
  map_pos_y?: number;
  latitude?: number | null;
  longitude?: number | null;
  force_hls?: boolean;
  is_active?: boolean;
  external_id?: string | null;
  tags?: string[] | Record<string, unknown> | null;
}

export interface CameraUpdate {
  name?: string;
  stream_url?: string;
  protocol?: CameraProtocol;
  description?: string;
  location_id?: string;
  is_active?: boolean;
  /** E-Map position 0–100 (% of floor plan). */
  map_pos_x?: number | null;
  map_pos_y?: number | null;
  /** Geo coordinates for Command Center map. */
  latitude?: number | null;
  longitude?: number | null;
  force_hls?: boolean;
  external_id?: string | null;
  tags?: string[] | Record<string, unknown> | null;
}

export interface CameraResponse {
  id: string;
  company_id: string;
  location_id: string | null;
  name: string;
  stream_url: string;
  protocol: string;
  description: string | null;
  is_active: boolean;
  map_pos_x?: number | null;
  map_pos_y?: number | null;
  latitude?: number | null;
  longitude?: number | null;
  force_hls?: boolean;
  /** Still image for grid card (captured from live preview). */
  preview_image_url?: string | null;
  last_ping_at?: string | null;
  connectivity_status?: 'online' | 'offline' | 'unknown' | string;
  last_ping_latency_ms?: number | null;
  external_id?: string | null;
  tags?: string[] | Record<string, unknown> | null;
  /** Running pipelines stopped when stream URL / disable changed (PUT only). */
  pipelines_stopped?: number;
  created_at: string;
  updated_at: string;
}

// ── AI Model ──

export interface AIModelCreate {
  name: string;
  model_type: string;
  file_path?: string;
  version?: string;
  algorithm_code?: string | null;
  config?: Record<string, unknown> | null;
  /** ไม่ส่ง หรือ `null` = สร้างโมเดลให้ทุกบริษัท (superadmin) */
  company_id?: string | null;
}

export interface AIModelUpdate {
  name?: string;
  file_path?: string;
  algorithm_code?: string | null;
  version?: string;
  config?: Record<string, unknown> | null;
  is_active?: boolean;
}

export interface AIModelResponse {
  id: string;
  company_id: string;
  name: string;
  model_type: string;
  file_path: string | null;
  algorithm_code?: string | null;
  version: string | null;
  config: Record<string, unknown> | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  class_list?: string[] | null;
  /** Owning tenant name — populated by superadmin `GET /superadmin/models` only. */
  company_name?: string | null;
}

/** Tenant ``GET /ai-models`` list row (enriched). */
export interface AIModelListItem extends AIModelResponse {
  pipelines_count?: number;
  map50?: number | null;
  map50_95?: number | null;
  has_promoted_evaluation?: boolean;
  file_exists?: boolean;
  runtime_ready?: boolean;
}

export interface AIModelVersionEntry {
  path: string;
  changed_at?: string | null;
  changed_by?: string | null;
  label?: string | null;
  file_exists: boolean;
  /** Phase 2.8 — disk metadata for the on-disk weight file (best-effort). */
  file_size_bytes?: number | null;
  file_sha256?: string | null;
}

export interface AIModelVersionsResponse {
  model_id: string;
  current_file_path: string | null;
  current_file_exists: boolean;
  /** Phase 2.8 — disk metadata for the currently-active weight file. */
  current_file_size_bytes?: number | null;
  current_file_sha256?: string | null;
  previous_file_paths: string[];
  versions: AIModelVersionEntry[];
}

export interface AIModelVersionCompareResponse {
  available: boolean;
  reason?: string | null;
  model_key?: string | null;
  candidate_version?: string | null;
  baseline_version?: string | null;
  candidate_score?: number | null;
  baseline_score?: number | null;
  delta?: number | null;
  passed?: boolean | null;
  metric?: string | null;
  status?: string | null;
  compare_id?: string | null;
  synthetic?: boolean | null;
  error?: string | null;
}

export interface AIModelRollbackRequest {
  target_file_path: string;
  restart_pipelines?: boolean;
}

export interface AIModelUploadWeightResponse {
  file_path: string;
  original_filename: string;
}

export interface AIModelStatsTypeRow {
  event_type: string;
  count: number;
}

export interface AIModelStatsDayRow {
  date: string;
  count: number;
}

export interface AIModelStatsResponse {
  model_id: string;
  company_id: string;
  days: number;
  total_events: number;
  avg_confidence: number | null;
  events_by_day: AIModelStatsDayRow[];
  top_event_types: AIModelStatsTypeRow[];
}

// ── Pipeline ──

export interface PipelineCreate {
  camera_id: string;
  model_id: string;
  name?: string | null;
  ai_config?: Record<string, unknown>;
}

export interface PipelineUpdate {
  name?: string | null;
  ai_config?: Record<string, unknown>;
  is_active?: boolean;
}

export interface PipelineResponse {
  id: string;
  camera_id: string;
  model_id: string;
  name?: string | null;
  display_name?: string | null;
  ai_config: Record<string, unknown> | null;
  is_active: boolean;
  status: string;
  last_error_message?: string | null;
  last_error_at?: string | null;
  last_started_at?: string | null;
  last_stopped_at?: string | null;
  created_at: string;
  updated_at: string;
  /** Primary AIModel.model_type from API (face monitor filter). */
  model_type?: string | null;
  /** Denormalized for list/detail UI (requires API eager load). */
  camera_name?: string | null;
  camera_protocol?: string | null;
  camera_stream_url?: string | null;
  model_name?: string | null;
  location_name?: string | null;
}

export interface PipelineListSummary {
  running: number;
  stopped: number;
  error: number;
  total: number;
}

export interface PipelineListResponse {
  items: PipelineResponse[];
  total: number;
  summary?: PipelineListSummary;
}

export interface PipelineBulkActionResponse {
  ok: number;
  failed: number;
  errors: string[];
}

export interface PipelineHealthResponse {
  pipeline_id: string;
  db_status: string;
  worker_heartbeat: boolean;
  healthy: boolean;
}

