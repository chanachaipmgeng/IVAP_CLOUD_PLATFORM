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
