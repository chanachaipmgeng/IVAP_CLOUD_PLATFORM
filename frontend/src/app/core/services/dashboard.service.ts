import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';

export interface DashboardSummary {
  total_events: number;
  pending_events: number;
  active_cameras: number;
  running_pipelines: number;
}

export interface EventsByDay {
  date: string;
  count: number;
}

export interface EventsByType {
  event_type: string;
  count: number;
}

export interface EventsByStatus {
  status: string;
  count: number;
}

@Injectable({ providedIn: 'root' })
export class DashboardService {
  private http = inject(HttpClient);
  private baseUrl = `${environment.apiUrl}/dashboard`;

  getSummary(companyId?: string): Observable<DashboardSummary> {
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    return this.http.get<DashboardSummary>(`${this.baseUrl}/summary`, { params });
  }

  getEventsByDay(days = 7, companyId?: string): Observable<EventsByDay[]> {
    let params = new HttpParams().set('days', days);
    if (companyId) params = params.set('company_id', companyId);
    return this.http.get<EventsByDay[]>(`${this.baseUrl}/events-by-day`, { params });
  }

  getEventsByType(days = 30, companyId?: string): Observable<EventsByType[]> {
    let params = new HttpParams().set('days', days);
    if (companyId) params = params.set('company_id', companyId);
    return this.http.get<EventsByType[]>(`${this.baseUrl}/events-by-type`, { params });
  }

  getEventsByStatus(companyId?: string): Observable<EventsByStatus[]> {
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    return this.http.get<EventsByStatus[]>(`${this.baseUrl}/events-by-status`, { params });
  }
}
