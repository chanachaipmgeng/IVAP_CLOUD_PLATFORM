export interface AlgorithmDefinition {
  id: string;
  code: string;
  name: string;
  category: string;
  description: string;
  model_type: string;
  default_weights: string | null;
  default_config: Record<string, unknown> | null;
  /** Phase 3.5 — JSON Schema describing valid ``default_config`` fields. */
  config_schema?: Record<string, unknown> | null;
  supported_events: string[] | null;
  icon: string | null;
  is_builtin: boolean;
  is_active: boolean;
  /** False when a custom_logic algorithm has no worker plug-in. */
  runtime_ready?: boolean;
  created_at: string;
  updated_at: string;
}

export interface AlgorithmCategory {
  category: string;
  count: number;
}

export interface PipelineAlgorithmConfig {
  algorithm_code: string;
  model_type?: string;
  model_path?: string;
  confidence?: number;
  nms_threshold?: number;
  condition?: string;
  interval_frames?: number;
  /** Per-step override for ``should_trigger_event`` (worker). */
  event_threshold?: number;
}
