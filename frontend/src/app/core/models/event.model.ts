export interface EventResponse {
  id: string;
  pipeline_id: string;
  company_id: string;
  event_type: string;
  payload: Record<string, unknown> | null;
  snapshot_url: string | null;
  confidence: number | null;
  created_at: string;
}

export interface EventListResponse {
  items: EventResponse[];
  total: number;
}

export interface EventFilter {
  pipeline_id?: string;
  event_type?: string;
  start_date?: string;
  end_date?: string;
  company_id?: string;
  skip?: number;
  limit?: number;
}
