export interface Token {
  access_token: string;
  token_type: string;
  refresh_token?: string | null;
  /** Policy requires TOTP for this account but none is enrolled — the token
   * only opens the enrollment endpoints until setup completes. */
  mfa_setup_required?: boolean;
}

export interface TokenPayload {
  sub: string;
  company_id: string | null;
  role: string;
  assigned_role_code?: string | null;
  permissions?: string[];
  /** Set when policy requires TOTP and the holder has not enrolled — the API
   * refuses everything but the enrollment endpoints while it is true. */
  mfa_pending?: boolean;
  exp: number;
}

export interface UserLogin {
  email: string;
  password: string;
  /** TOTP code — backend answers 401 "MFA code required" when the account has MFA on. */
  otp_code?: string;
}

export interface MfaSetupResponse {
  secret: string;
  otpauth_url: string;
  /** Inline `<svg>` QR rendered by the API (secret is the manual fallback). */
  qr_svg?: string;
}

/** Effective MFA enrollment requirements for the tenant. */
export interface SecurityPolicy {
  mfa_required_roles: string[];
  /** Deploy-level floor — rendered locked; a tenant may add, never remove. */
  platform_required_roles: string[];
  available_roles: string[];
}

export interface AccessRequest {
  email: string;
  full_name: string;
  company_name: string;
  phone?: string;
  message?: string;
}

export interface ForgotPasswordRequest {
  email: string;
}

export interface AuthPublicMessage {
  message: string;
}

export interface SsoDiscoverOption {
  id: string;
  name: string;
  provider_type: string;
}

export interface UserCreate {
  email: string;
  password: string;
  full_name: string;
  role: 'superadmin' | 'company_admin' | 'user';
  company_id?: string;
  employee_profile?: UserEmployeeProfile;
}

export interface UserEmployeeProfile {
  phone?: string | null;
  employee_id?: string | null;
  department?: string | null;
  job_title?: string | null;
  notes?: string | null;
}

export interface UserUpdate {
  full_name?: string;
  role?: 'superadmin' | 'company_admin' | 'user';
  is_active?: boolean;
  employee_profile?: UserEmployeeProfile;
}

export interface UserSelfUpdate {
  full_name: string;
  employee_profile?: UserEmployeeProfile;
}

export interface UserResponse {
  id: string;
  email: string;
  full_name: string;
  role: string;
  /** Effective tenant RBAC role (includes custom roles). */
  assigned_role_code?: string | null;
  assigned_role_name?: string | null;
  company_id: string | null;
  plan_tier?: string | null;
  max_cameras?: number | null;
  is_active: boolean;
  mfa_enabled?: boolean;
  has_face_enrolled: boolean;
  avatar_url?: string | null;
  phone?: string | null;
  employee_id?: string | null;
  department?: string | null;
  job_title?: string | null;
  notes?: string | null;
  created_at: string;
  updated_at: string;
}

/** MatDialog data for {@link UserDialogComponent} (supports superadmin acting on ``company_id``). */
export interface UserDialogData {
  user: UserResponse | null;
  /** When superadmin manages a tenant, pass the same ``company_id`` as in the URL query. */
  companyId?: string | null;
  /** Opened from `/superadmin/users` — company picker + platform superadmin create. */
  platformContext?: boolean;
  /** Tenant list for company picker (platform users page). */
  companies?: { id: string; name: string }[];
  /** Pre-select create flow: tenant user vs platform superadmin. */
  createAccountType?: 'tenant' | 'platform';
}

/** Body of POST /users/:id/face/enroll when API returns 202 (queued to inference worker). */
export type FaceEnrollApiResponse = UserResponse & {
  status?: 'queued';
  job_id?: string;
  message?: string;
};

export interface UserListResponse {
  items: UserResponse[];
  total: number;
}

/** ``GET /superadmin/users`` row (includes tenant company name). */
export interface PlatformUserResponse extends UserResponse {
  company_name: string | null;
}

export interface PlatformUserListResponse {
  items: PlatformUserResponse[];
  total: number;
}
