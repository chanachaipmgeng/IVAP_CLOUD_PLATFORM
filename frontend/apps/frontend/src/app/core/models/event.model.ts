export interface EventSummaryCounts {
  total: number;
  pending: number;
  handled: number;
  dismissed: number;
}

export interface EventResponse {
  id: string;
  pipeline_id: string;
  camera_id?: string | null;
  company_id: string;
  event_type: string;
  payload: Record<string, unknown> | null;
  snapshot_url: string | null;
  clip_url: string | null;
  confidence: number | null;
  status: string;
  handled_by: string | null;
  handled_at: string | null;
  created_at: string;
  camera_name?: string | null;
  pipeline_label?: string | null;
  handled_by_name?: string | null;
  snapshot_thumbnail_url?: string | null;
  ai_model_version_id?: string | null;
  dedup_key?: string | null;
  severity?: string;
  assigned_to?: string | null;
  sla_due_at?: string | null;
}

export interface EventListResponse {
  items: EventResponse[];
  total: number;
  summary?: EventSummaryCounts | null;
}

export interface EventFilter {
  pipeline_id?: string;
  /** Filter by camera UUID (matches ``Event.camera_id``). */
  camera_id?: string;
  event_type?: string;
  status?: string;
  start_date?: string;
  end_date?: string;
  /** Keyword: server matches event_type or JSON payload text (ilike). */
  q?: string;
  company_id?: string;
  skip?: number;
  limit?: number;
}

/** Query params for `GET /events/faces` (event_type fixed to face_recognition server-side). */
export interface FaceEventFilter {
  pipeline_id?: string;
  camera_id?: string;
  status?: string;
  start_date?: string;
  end_date?: string;
  q?: string;
  company_id?: string;
  skip?: number;
  limit?: number;
}

export interface EventHandleRequest {
  status: 'handled' | 'dismissed';
}

/** Per-camera event aggregation — `GET /events/stats/by-camera` (Command Center). */
export interface EventCameraStats {
  camera_id: string;
  total: number;
  critical: number;
  warning: number;
  info: number;
  pending: number;
  last_event_at: string | null;
}

export interface EventCameraStatsResponse {
  items: EventCameraStats[];
  hours: number;
}

export interface BulkDeleteEventsRequest {
  event_ids?: string[];
  pipeline_id?: string;
  camera_id?: string;
  event_type?: string;
  status?: string;
  start_date?: string;
  end_date?: string;
  q?: string;
  delete_media?: boolean;
}

export interface BulkDeleteEventsResponse {
  deleted: number;
  media_files_removed: number;
}
