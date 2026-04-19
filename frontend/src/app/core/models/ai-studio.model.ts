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

export interface DatasetDetailResponse extends DatasetResponse {
  images: DatasetImageResponse[];
}

export interface TrainingJobCreate {
  dataset_id: string;
  base_model?: string;
  config?: Record<string, unknown>;
}

export interface TrainingJobResponse {
  id: string;
  company_id: string;
  dataset_id: string;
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
}

export interface PlaygroundDetection {
  label?: string;
  confidence?: number;
  bbox?: number[];
  [key: string]: unknown;
}

export interface PlaygroundResult {
  detections: PlaygroundDetection[];
  annotated_image_url: string | null;
  processing_time_ms: number;
  demo_mode?: boolean;
  demo_message?: string | null;
}
