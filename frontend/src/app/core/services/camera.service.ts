import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import { CameraCreate, CameraResponse, CameraUpdate } from '../models';

@Injectable({ providedIn: 'root' })
export class CameraService {
  private http = inject(HttpClient);
  private baseUrl = `${environment.apiUrl}/cameras`;

  list(companyId?: string): Observable<CameraResponse[]> {
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    return this.http.get<CameraResponse[]>(this.baseUrl, { params });
  }

  create(data: CameraCreate): Observable<CameraResponse> {
    return this.http.post<CameraResponse>(this.baseUrl, data);
  }

  getById(id: string, companyId?: string): Observable<CameraResponse> {
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    return this.http.get<CameraResponse>(`${this.baseUrl}/${id}`, { params });
  }

  update(id: string, data: CameraUpdate, companyId?: string): Observable<CameraResponse> {
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    return this.http.put<CameraResponse>(`${this.baseUrl}/${id}`, data, { params });
  }

  delete(id: string, companyId?: string): Observable<void> {
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    return this.http.delete<void>(`${this.baseUrl}/${id}`, { params });
  }
}
