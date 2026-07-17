import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams, HttpResponse } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  FaceEnrollApiResponse,
  UserCreate,
  UserListResponse,
  UserResponse,
  UserSelfUpdate,
  UserUpdate,
} from '../models';

@Injectable({ providedIn: 'root' })
export class UserService {
  private http = inject(HttpClient);
  private baseUrl = `${environment.apiUrl}/users`;

  create(data: UserCreate): Observable<UserResponse> {
    return this.http.post<UserResponse>(this.baseUrl, data);
  }

  list(params: { company_id?: string; skip?: number; limit?: number; q?: string } = {}): Observable<UserListResponse> {
    let httpParams = new HttpParams();
    if (params.company_id) httpParams = httpParams.set('company_id', params.company_id);
    if (params.skip != null) httpParams = httpParams.set('skip', params.skip);
    if (params.limit != null) httpParams = httpParams.set('limit', params.limit);
    if (params.q?.trim()) httpParams = httpParams.set('q', params.q.trim());
    return this.http.get<UserListResponse>(this.baseUrl, { params: httpParams });
  }

  getById(id: string): Observable<UserResponse> {
    return this.http.get<UserResponse>(`${this.baseUrl}/${id}`);
  }

  update(id: string, data: UserUpdate): Observable<UserResponse> {
    return this.http.put<UserResponse>(`${this.baseUrl}/${id}`, data);
  }

  updateMe(data: UserSelfUpdate): Observable<UserResponse> {
    return this.http.put<UserResponse>(`${this.baseUrl}/me`, data);
  }

  uploadMyAvatar(file: File): Observable<UserResponse> {
    const formData = new FormData();
    formData.append('file', file);
    return this.http.post<UserResponse>(`${this.baseUrl}/me/avatar`, formData);
  }

  deleteMyAvatar(): Observable<UserResponse> {
    return this.http.delete<UserResponse>(`${this.baseUrl}/me/avatar`);
  }

  deactivate(id: string): Observable<UserResponse> {
    return this.http.delete<UserResponse>(`${this.baseUrl}/${id}`);
  }

  uploadFace(id: string, file: File): Observable<HttpResponse<FaceEnrollApiResponse>> {
    const formData = new FormData();
    formData.append('file', file);
    return this.http.post<FaceEnrollApiResponse>(`${this.baseUrl}/${id}/face/enroll`, formData, {
      observe: 'response',
    });
  }

  enrollFaceBlob(
    id: string,
    blob: Blob,
    filename = 'webcam.jpg',
  ): Observable<HttpResponse<FaceEnrollApiResponse>> {
    const formData = new FormData();
    formData.append('file', blob, filename);
    return this.http.post<FaceEnrollApiResponse>(`${this.baseUrl}/${id}/face/enroll`, formData, {
      observe: 'response',
    });
  }

  /** Remove stored face embedding (company_admin / superadmin). */
  clearFace(id: string): Observable<UserResponse> {
    return this.http.delete<UserResponse>(`${this.baseUrl}/${id}/face`);
  }

  uploadAvatar(id: string, file: File): Observable<UserResponse> {
    const formData = new FormData();
    formData.append('file', file);
    return this.http.post<UserResponse>(`${this.baseUrl}/${id}/avatar`, formData);
  }

  deleteAvatar(id: string): Observable<UserResponse> {
    return this.http.delete<UserResponse>(`${this.baseUrl}/${id}/avatar`);
  }
}
