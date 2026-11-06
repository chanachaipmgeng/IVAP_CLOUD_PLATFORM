export interface CompanyCreate {
  name: string;
  slug: string;
  description?: string | null;
  plan_tier?: string;
  max_cameras?: number | null;
  max_pipelines?: number | null;
  max_concurrent_running_pipelines?: number | null;
  max_storage_bytes?: number | null;
  default_timezone?: string;
  legal_name?: string | null;
  contact_email?: string | null;
  contact_phone?: string | null;
  locale?: 'th' | 'en';
}

export interface CompanyUpdate {
  name?: string;
  description?: string | null;
  is_active?: boolean;
  plan_tier?: string;
  max_cameras?: number | null;
  max_pipelines?: number | null;
  max_concurrent_running_pipelines?: number | null;
  max_storage_bytes?: number | null;
  default_timezone?: string;
  legal_name?: string | null;
  contact_email?: string | null;
  contact_phone?: string | null;
  locale?: 'th' | 'en';
  feature_overrides?: Record<string, unknown> | null;
}

export interface CompanyResponse {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  is_active: boolean;
  plan_tier?: string;
  max_cameras?: number | null;
  max_pipelines?: number | null;
  max_concurrent_running_pipelines?: number;
  max_storage_bytes?: number | null;
  default_timezone?: string;
  logo_url?: string | null;
  legal_name?: string | null;
  contact_email?: string | null;
  contact_phone?: string | null;
  locale?: string;
  feature_overrides?: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}

/** GET/PUT /settings/company — tenant company profile */
export interface CompanyProfileResponse {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  logo_url: string | null;
  legal_name: string | null;
  contact_email: string | null;
  contact_phone: string | null;
  locale: string;
  default_timezone: string;
}

export interface CompanyProfileUpdate {
  name?: string;
  description?: string | null;
  legal_name?: string | null;
  contact_email?: string | null;
  contact_phone?: string | null;
  locale?: 'th' | 'en';
  default_timezone?: string;
}

/** GET /superadmin/companies/{id}/usage */
export interface CompanyUsageStats {
  company_id: string;
  camera_count: number;
  pipeline_count: number;
  events_last_30d: number;
}
