export interface NotificationSettingsUpdate {
  line_notify_token?: string | null;
  webhook_url?: string | null;
  notification_enabled?: boolean;
  notification_channels?: Record<string, unknown>;
}

export interface AIDefaultConfigUpdate {
  ai_default_config?: Record<string, unknown>;
}

export interface SessionPolicyUpdate {
  idle_timeout_minutes?: number | null;
  idle_warning_lead_minutes?: number | null;
}

export interface RetentionPolicyUpdate {
  events_days?: number | null;
  recordings_days?: number | null;
  clips_days?: number | null;
  snapshots_days?: number | null;
  playground_days?: number | null;
  exports_days?: number | null;
  camera_streams_days?: number | null;
  floor_plans_days?: number | null;
}

export interface SessionPolicyResponse {
  idle_timeout_minutes: number;
  idle_warning_lead_minutes: number;
  access_token_expire_minutes: number;
  refresh_token_enabled: boolean;
}

export interface CompanySettingResponse {
  id: string;
  company_id: string;
  line_notify_token: string | null;
  webhook_url: string | null;
  notification_enabled: boolean;
  notification_channels: Record<string, unknown> | null;
  ai_default_config: Record<string, unknown> | null;
  session_policy?: Record<string, unknown> | null;
  retention_policy?: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}

export type NotificationTestChannel = 'line' | 'webhook' | 'email' | 'telegram' | 'discord';

export interface TestNotificationRequest {
  channel: NotificationTestChannel;
}

export interface TestNotificationResponse {
  success: boolean;
  channel: string;
  latency_ms: number;
  detail: string | null;
}
