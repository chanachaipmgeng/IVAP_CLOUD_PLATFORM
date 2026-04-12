// ── Location ──

export interface LocationCreate {
  name: string;
  address?: string;
  company_id: string;
}

export interface LocationUpdate {
  name?: string;
  address?: string;
  is_active?: boolean;
}

export interface LocationResponse {
  id: string;
  company_id: string;
  name: string;
  address: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

// ── Camera ──

export type CameraProtocol = 'rtsp' | 'rtmp' | 'http' | 'gb28181';

export interface CameraCreate {
  name: string;
  stream_url: string;
  protocol?: CameraProtocol;
  description?: string;
  company_id: string;
  location_id?: string;
}

export interface CameraUpdate {
  name?: string;
  stream_url?: string;
  protocol?: CameraProtocol;
  description?: string;
  location_id?: string;
  is_active?: boolean;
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
  created_at: string;
  updated_at: string;
}

// ── AI Model ──

export interface AIModelCreate {
  name: string;
  model_type: string;
  file_path?: string;
  version?: string;
  config?: Record<string, unknown>;
  company_id: string;
}

export interface AIModelUpdate {
  name?: string;
  file_path?: string;
  version?: string;
  config?: Record<string, unknown>;
  is_active?: boolean;
}

export interface AIModelResponse {
  id: string;
  company_id: string;
  name: string;
  model_type: string;
  file_path: string | null;
  version: string | null;
  config: Record<string, unknown> | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

// ── Pipeline ──

export interface PipelineCreate {
  camera_id: string;
  model_id: string;
  ai_config?: Record<string, unknown>;
}

export interface PipelineUpdate {
  ai_config?: Record<string, unknown>;
  is_active?: boolean;
}

export interface PipelineResponse {
  id: string;
  camera_id: string;
  model_id: string;
  ai_config: Record<string, unknown> | null;
  is_active: boolean;
  status: string;
  created_at: string;
  updated_at: string;
  /** Primary AIModel.model_type from API (face monitor filter). */
  model_type?: string | null;
}
