export interface CompanyCreate {
  name: string;
  slug: string;
  description?: string;
}

export interface CompanyUpdate {
  name?: string;
  description?: string;
  is_active?: boolean;
}

export interface CompanyResponse {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

/** GET /superadmin/companies/{id}/usage */
export interface CompanyUsageStats {
  company_id: string;
  camera_count: number;
  pipeline_count: number;
  events_last_30d: number;
}
