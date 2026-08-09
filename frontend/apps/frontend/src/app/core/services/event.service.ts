import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  BulkDeleteEventsRequest,
  BulkDeleteEventsResponse,
  EventCameraStatsResponse,
  EventFilter,
  EventHandleRequest,
  EventListResponse,
  EventResponse,
  FaceEventFilter,
  NotificationDeliveryResponse,
} from '../models';
import { buildEventFilterParams, buildFaceEventFilterParams } from '../utils/http-params';

@Injectable({ providedIn: 'root' })
export class EventService {
  private http = inject(HttpClient);
  private baseUrl = `${environment.apiUrl}/events`;

  list(filters: EventFilter = {}): Observable<EventListResponse> {
    const params = buildEventFilterParams(filters);
    return this.http.get<EventListResponse>(this.baseUrl, { params });
  }

  listFaces(filters: FaceEventFilter = {}): Observable<EventListResponse> {
    const params = buildFaceEventFilterParams(filters);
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

  /** Per-camera event aggregation for the Command Center risk map. */
  getStatsByCamera(hours = 24): Observable<EventCameraStatsResponse> {
    const params = new HttpParams().set('hours', String(hours));
    return this.http.get<EventCameraStatsResponse>(`${this.baseUrl}/stats/by-camera`, { params });
  }

  /** Delete events by id list and/or filter range (includes snapshot/clip files). */
  bulkDelete(body: BulkDeleteEventsRequest): Observable<BulkDeleteEventsResponse> {
    return this.http.post<BulkDeleteEventsResponse>(`${this.baseUrl}/bulk-delete`, body);
  }

  listNotificationDeliveries(
    eventId: string,
    companyId?: string,
    limit = 50,
  ): Observable<NotificationDeliveryResponse[]> {
    let params = new HttpParams().set('limit', String(limit));
    if (companyId) params = params.set('company_id', companyId);
    return this.http.get<NotificationDeliveryResponse[]>(
      `${this.baseUrl}/${eventId}/notification-deliveries`,
      { params },
    );
  }
}
