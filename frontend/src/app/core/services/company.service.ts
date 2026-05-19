import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import { CompanyCreate, CompanyResponse, CompanyUpdate, CompanyUsageStats } from '../models';

@Injectable({ providedIn: 'root' })
export class CompanyService {
  private http = inject(HttpClient);
  private baseUrl = `${environment.apiUrl}/superadmin/companies`;

  list(params: { skip?: number; limit?: number; is_active?: boolean } = {}): Observable<CompanyResponse[]> {
    let httpParams = new HttpParams();
    if (params.skip != null) httpParams = httpParams.set('skip', params.skip);
    if (params.limit != null) httpParams = httpParams.set('limit', params.limit);
    if (params.is_active != null) httpParams = httpParams.set('is_active', params.is_active);
    return this.http.get<CompanyResponse[]>(this.baseUrl, { params: httpParams });
  }

  create(data: CompanyCreate): Observable<CompanyResponse> {
    return this.http.post<CompanyResponse>(this.baseUrl, data);
  }

  getById(id: string): Observable<CompanyResponse> {
    return this.http.get<CompanyResponse>(`${this.baseUrl}/${id}`);
  }

  getUsage(id: string): Observable<CompanyUsageStats> {
    return this.http.get<CompanyUsageStats>(`${this.baseUrl}/${id}/usage`);
  }

  update(id: string, data: CompanyUpdate): Observable<CompanyResponse> {
    return this.http.put<CompanyResponse>(`${this.baseUrl}/${id}`, data);
  }
}
