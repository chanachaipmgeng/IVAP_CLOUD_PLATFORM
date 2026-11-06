import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';

export interface ApiKeyRow {
  id: string;
  name: string;
  prefix: string;
  scopes: string[];
  is_active: boolean;
  last_used_at: string | null;
  expires_at: string | null;
  created_at: string;
  grace_until?: string | null;
  previous_prefix?: string | null;
}

export interface ApiKeyCreated extends ApiKeyRow {
  raw_key: string;
}

export interface ApiKeyListResponse {
  items: ApiKeyRow[];
}

@Injectable({ providedIn: 'root' })
export class ApiKeyService {
  private http = inject(HttpClient);
  private baseUrl = `${environment.apiUrl}/api-keys`;

  list(): Observable<ApiKeyListResponse> {
    return this.http.get<ApiKeyListResponse>(this.baseUrl);
  }

  create(name: string, scopes?: string[]): Observable<ApiKeyCreated> {
    return this.http.post<ApiKeyCreated>(this.baseUrl, { name, scopes: scopes?.length ? scopes : null });
  }

  revoke(id: string): Observable<ApiKeyRow> {
    return this.http.delete<ApiKeyRow>(`${this.baseUrl}/${id}`);
  }

  rotate(id: string, graceSeconds?: number): Observable<ApiKeyCreated> {
    const body = graceSeconds != null ? { grace_seconds: graceSeconds } : {};
    return this.http.post<ApiKeyCreated>(`${this.baseUrl}/${id}/rotate`, body);
  }
}
