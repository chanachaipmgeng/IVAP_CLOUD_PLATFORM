import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  EventFilter,
  EventHandleRequest,
  EventListResponse,
  EventResponse,
  FaceEventFilter,
} from '../models';

@Injectable({ providedIn: 'root' })
export class EventService {
  private http = inject(HttpClient);
  private baseUrl = `${environment.apiUrl}/events`;

  list(filters: EventFilter = {}): Observable<EventListResponse> {
    let params = new HttpParams();
    if (filters.company_id) params = params.set('company_id', filters.company_id);
    if (filters.pipeline_id) params = params.set('pipeline_id', filters.pipeline_id);
    if (filters.camera_id) params = params.set('camera_id', filters.camera_id);
    if (filters.event_type) params = params.set('event_type', filters.event_type);
    if (filters.status) params = params.set('status', filters.status);
    if (filters.start_date) params = params.set('start_date', filters.start_date);
    if (filters.end_date) params = params.set('end_date', filters.end_date);
    if (filters.q?.trim()) params = params.set('q', filters.q.trim());
    if (filters.skip != null) params = params.set('skip', filters.skip);
    if (filters.limit != null) params = params.set('limit', filters.limit);
    return this.http.get<EventListResponse>(this.baseUrl, { params });
  }

  listFaces(filters: FaceEventFilter = {}): Observable<EventListResponse> {
    let params = new HttpParams();
    if (filters.company_id) params = params.set('company_id', filters.company_id);
    if (filters.pipeline_id) params = params.set('pipeline_id', filters.pipeline_id);
    if (filters.camera_id) params = params.set('camera_id', filters.camera_id);
    if (filters.status) params = params.set('status', filters.status);
    if (filters.start_date) params = params.set('start_date', filters.start_date);
    if (filters.end_date) params = params.set('end_date', filters.end_date);
    if (filters.q?.trim()) params = params.set('q', filters.q.trim());
    if (filters.skip != null) params = params.set('skip', String(filters.skip));
    if (filters.limit != null) params = params.set('limit', String(filters.limit));
    return this.http.get<EventListResponse>(`${this.baseUrl}/faces`, { params });
  }

  getById(id: string, companyId?: string): Observable<EventResponse> {
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    return this.http.get<EventResponse>(`${this.baseUrl}/${id}`, { params });
  }

  handle(id: string, data: EventHandleRequest): Observable<EventResponse> {
    return this.http.put<EventResponse>(`${this.baseUrl}/${id}/handle`, data);
  }

  /** Bulk update status ของ events หลายรายการพร้อมกัน (เฉพาะ pending events) */
  bulkHandle(
    eventIds: string[],
    status: 'handled' | 'dismissed',
  ): Observable<{ updated: number; status: string }> {
    return this.http.post<{ updated: number; status: string }>(
      `${this.baseUrl}/bulk-handle`,
      { event_ids: eventIds, status },
    );
  }

  getPendingCount(): Observable<{ count: number }> {
    return this.http.get<{ count: number }>(`${this.baseUrl}/pending-count`);
  }
}
