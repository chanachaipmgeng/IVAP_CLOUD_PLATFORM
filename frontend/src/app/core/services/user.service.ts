import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import { UserCreate, UserListResponse, UserResponse, UserUpdate } from '../models';

@Injectable({ providedIn: 'root' })
export class UserService {
  private http = inject(HttpClient);
  private baseUrl = `${environment.apiUrl}/users`;

  create(data: UserCreate): Observable<UserResponse> {
    return this.http.post<UserResponse>(this.baseUrl, data);
  }

  list(params: { company_id?: string; skip?: number; limit?: number } = {}): Observable<UserListResponse> {
    let httpParams = new HttpParams();
    if (params.company_id) httpParams = httpParams.set('company_id', params.company_id);
    if (params.skip != null) httpParams = httpParams.set('skip', params.skip);
    if (params.limit != null) httpParams = httpParams.set('limit', params.limit);
    return this.http.get<UserListResponse>(this.baseUrl, { params: httpParams });
  }

  getById(id: string): Observable<UserResponse> {
    return this.http.get<UserResponse>(`${this.baseUrl}/${id}`);
  }

  update(id: string, data: UserUpdate): Observable<UserResponse> {
    return this.http.put<UserResponse>(`${this.baseUrl}/${id}`, data);
  }

  deactivate(id: string): Observable<UserResponse> {
    return this.http.delete<UserResponse>(`${this.baseUrl}/${id}`);
  }

  uploadFace(id: string, file: File): Observable<UserResponse> {
    const formData = new FormData();
    formData.append('file', file);
    return this.http.post<UserResponse>(`${this.baseUrl}/${id}/face/enroll`, formData);
  }

  enrollFaceBlob(id: string, blob: Blob, filename = 'webcam.jpg'): Observable<UserResponse> {
    const formData = new FormData();
    formData.append('file', blob, filename);
    return this.http.post<UserResponse>(`${this.baseUrl}/${id}/face/enroll`, formData);
  }
}
