export interface NotificationSettingsUpdate {
  line_notify_token?: string;
  webhook_url?: string;
  notification_enabled?: boolean;
  notification_channels?: Record<string, unknown>;
}

export interface AIDefaultConfigUpdate {
  ai_default_config?: Record<string, unknown>;
}

export interface CompanySettingResponse {
  id: string;
  company_id: string;
  line_notify_token: string | null;
  webhook_url: string | null;
  notification_enabled: boolean;
  notification_channels: Record<string, unknown> | null;
  ai_default_config: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}
