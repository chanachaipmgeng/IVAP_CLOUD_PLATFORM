import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import type { PlatformUserListResponse } from '../models';

export interface AuditLogEntry {
  id: string;
  company_id: string | null;
  user_id: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  detail: Record<string, unknown> | null;
  ip_address: string | null;
  user_agent: string | null;
  created_at: string;
}

export interface AuditLogListResponse {
  items: AuditLogEntry[];
  total: number;
}

@Injectable({ providedIn: 'root' })
export class SuperadminPlatformService {
  private http = inject(HttpClient);
  private baseUrl = `${environment.apiUrl}/superadmin`;

  getFeatureFlags(): Observable<Record<string, boolean>> {
    return this.http.get<Record<string, boolean>>(`${this.baseUrl}/feature-flags`);
  }

  setFeatureFlag(flagName: string, enabled: boolean): Observable<{ flag: string; enabled: boolean }> {
    return this.http.put<{ flag: string; enabled: boolean }>(
      `${this.baseUrl}/feature-flags/${encodeURIComponent(flagName)}`,
      { enabled },
    );
  }

  listPlatformUsers(params: {
    skip?: number;
    limit?: number;
    company_id?: string;
    role?: string;
    q?: string;
  } = {}): Observable<PlatformUserListResponse> {
    let p = new HttpParams();
    if (params.skip != null) p = p.set('skip', String(params.skip));
    if (params.limit != null) p = p.set('limit', String(params.limit));
    if (params.company_id) p = p.set('company_id', params.company_id);
    if (params.role) p = p.set('role', params.role);
    if (params.q) p = p.set('q', params.q);
    return this.http.get<PlatformUserListResponse>(`${this.baseUrl}/users`, { params: p });
  }

  listAuditLogs(params: {
    skip?: number;
    limit?: number;
    company_id?: string;
    user_id?: string;
    action?: string;
    resource_type?: string;
  } = {}): Observable<AuditLogListResponse> {
    let p = new HttpParams();
    if (params.skip != null) p = p.set('skip', String(params.skip));
    if (params.limit != null) p = p.set('limit', String(params.limit));
    if (params.company_id) p = p.set('company_id', params.company_id);
    if (params.user_id) p = p.set('user_id', params.user_id);
    if (params.action) p = p.set('action', params.action);
    if (params.resource_type) p = p.set('resource_type', params.resource_type);
    return this.http.get<AuditLogListResponse>(`${this.baseUrl}/audit-logs`, { params: p });
  }
}
