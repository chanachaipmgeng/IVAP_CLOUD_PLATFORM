/** Enterprise P3–P5 API types */

export interface StreamCredentialStatus {
  configured: boolean;
  username_hint?: string | null;
  rotated_at?: string | null;
}

export interface StreamCredentialUpsert {
  username?: string | null;
  password?: string | null;
}

export interface SavedViewResponse {
  id: string;
  company_id: string;
  user_id: string;
  page_key: string;
  name: string;
  filters: Record<string, unknown>;
  is_shared: boolean;
  created_at: string;
  updated_at: string;
}

export interface SavedViewCreate {
  page_key: string;
  name: string;
  filters: Record<string, unknown>;
  is_shared?: boolean;
}

export interface DataExportJobResponse {
  id: string;
  company_id: string;
  requested_by_user_id: string | null;
  export_type: string;
  status: string;
  filter?: Record<string, unknown> | null;
  file_path: string | null;
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface DataExportJobCreate {
  export_type: string;
  filter?: Record<string, unknown> | null;
}

export interface WorkerNodeResponse {
  id: string;
  worker_id: string;
  hostname: string | null;
  worker_type: string;
  last_seen_at: string | null;
  metadata: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}

export interface SsoProviderResponse {
  id: string;
  company_id: string;
  provider_type: string;
  name: string;
  config: Record<string, unknown>;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface SsoProviderCreate {
  provider_type: 'oidc' | 'saml';
  name: string;
  config?: Record<string, unknown>;
  is_active?: boolean;
}

export interface RbacMeResponse {
  roles: string[];
  permissions: string[];
  rbac_strict: boolean;
}

export interface TenantRoleResponse {
  id: string;
  code: string;
  name: string;
  is_system: boolean;
  permissions: string[];
  description?: string | null;
}

export interface PermissionCatalogResponse {
  permissions: string[];
}

export interface TenantRoleCreate {
  code: string;
  name: string;
  description?: string | null;
  permissions: string[];
}

export interface TenantRoleUpdate {
  name?: string;
  description?: string | null;
  permissions?: string[];
}

export interface UserRoleAssignmentUpdate {
  role_id: string;
}

export interface UserRoleAssignmentResponse {
  user_id: string;
  role_id: string;
  role_code: string;
}

export interface NotificationDeliveryResponse {
  id: string;
  company_id: string;
  event_id: string | null;
  channel: string;
  status: string;
  latency_ms: number | null;
  error_detail: string | null;
  detail: Record<string, unknown> | null;
  created_at: string;
}
