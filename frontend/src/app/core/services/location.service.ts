import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import { LocationCreate, LocationResponse, LocationUpdate } from '../models';

@Injectable({ providedIn: 'root' })
export class LocationService {
  private http = inject(HttpClient);
  private baseUrl = `${environment.apiUrl}/locations`;

  list(): Observable<LocationResponse[]> {
    return this.http.get<LocationResponse[]>(this.baseUrl);
  }

  create(data: LocationCreate): Observable<LocationResponse> {
    return this.http.post<LocationResponse>(this.baseUrl, data);
  }

  getById(id: string): Observable<LocationResponse> {
    return this.http.get<LocationResponse>(`${this.baseUrl}/${id}`);
  }

  update(id: string, data: LocationUpdate): Observable<LocationResponse> {
    return this.http.put<LocationResponse>(`${this.baseUrl}/${id}`, data);
  }

  delete(id: string): Observable<void> {
    return this.http.delete<void>(`${this.baseUrl}/${id}`);
  }
}
