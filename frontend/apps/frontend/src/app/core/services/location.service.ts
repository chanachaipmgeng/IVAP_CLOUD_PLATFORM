import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import { LocationCreate, LocationResponse, LocationUpdate } from '../models';

@Injectable({ providedIn: 'root' })
export class LocationService {
  private http = inject(HttpClient);
  private baseUrl = `${environment.apiUrl}/locations`;

  list(companyId?: string): Observable<LocationResponse[]> {
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    return this.http.get<LocationResponse[]>(this.baseUrl, { params });
  }

  create(data: LocationCreate): Observable<LocationResponse> {
    return this.http.post<LocationResponse>(this.baseUrl, data);
  }

  getById(id: string, companyId?: string): Observable<LocationResponse> {
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    return this.http.get<LocationResponse>(`${this.baseUrl}/${id}`, { params });
  }

  uploadFloorPlan(id: string, file: File, companyId?: string): Observable<LocationResponse> {
    const form = new FormData();
    form.append('file', file);
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    return this.http.post<LocationResponse>(`${this.baseUrl}/${id}/floor-plan`, form, { params });
  }

  update(id: string, data: LocationUpdate): Observable<LocationResponse> {
    return this.http.put<LocationResponse>(`${this.baseUrl}/${id}`, data);
  }

  delete(id: string): Observable<void> {
    return this.http.delete<void>(`${this.baseUrl}/${id}`);
  }
}
