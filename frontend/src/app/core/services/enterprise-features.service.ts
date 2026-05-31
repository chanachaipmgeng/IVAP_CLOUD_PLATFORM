import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';

export interface DriftAlert {
  id: string;
  company_id: string;
  pipeline_id: string;
  model_id?: string;
  alert_type: string;
  metric_name: string;
  metric_value: number;
  threshold_value: number;
  status: 'pending' | 'acknowledged' | 'resolved';
  acknowledged_by?: string;
  acknowledged_at?: string;
  created_at: string;
}

export interface DriftAlertListResponse {
  items: DriftAlert[];
  total: number;
}

export interface CameraHealth {
  camera_id: string;
  name?: string;
  fps: number;
  blur_score: number;
  brightness_score: number;
  drops: number;
}

export interface DataExportJob {
  id: string;
  company_id: string;
  requested_by_user_id: string;
  export_type: string;
  status: 'pending' | 'processing' | 'completed' | 'failed';
  filters?: Record<string, any>;
  file_url?: string;
  file_size_bytes?: number;
  error_message?: string;
  started_at?: string;
  completed_at?: string;
  created_at: string;
}

export interface NotificationDelivery {
  id: string;
  company_id: string;
  event_id?: string;
  channel: string;
  status: 'sent' | 'failed';
  latency_ms?: number;
  error_detail?: string;
  detail?: Record<string, any>;
  created_at: string;
}

@Injectable({
  providedIn: 'root'
})
export class EnterpriseFeaturesService {
  private http = inject(HttpClient);
  private apiUrl = environment.apiUrl;

  // Drift Alerts
  getDriftAlerts(skip: number = 0, limit: number = 50): Observable<DriftAlertListResponse> {
    const params = new HttpParams().set('skip', skip).set('limit', limit);
    return this.http.get<DriftAlertListResponse>(`${this.apiUrl}/drift-alerts`, { params });
  }

  acknowledgeDriftAlert(id: string): Observable<DriftAlert> {
    return this.http.put<DriftAlert>(`${this.apiUrl}/drift-alerts/${id}/acknowledge`, {});
  }

  resolveDriftAlert(id: string): Observable<DriftAlert> {
    return this.http.put<DriftAlert>(`${this.apiUrl}/drift-alerts/${id}/resolve`, {});
  }

  // Camera Health (NOC)
  getCameraHealth(hours: number = 24): Observable<CameraHealth[]> {
    const params = new HttpParams().set('hours', hours);
    return this.http.get<CameraHealth[]>(`${this.apiUrl}/dashboard/camera-health`, { params });
  }

  // Data Exports
  getDataExportJobs(limit: number = 50): Observable<DataExportJob[]> {
    const params = new HttpParams().set('limit', limit);
    return this.http.get<DataExportJob[]>(`${this.apiUrl}/enterprise/export-jobs`, { params });
  }

  createDataExportJob(exportType: string, filter?: Record<string, any>): Observable<DataExportJob> {
    return this.http.post<DataExportJob>(`${this.apiUrl}/enterprise/export-jobs`, {
      export_type: exportType,
      filter: filter || {}
    });
  }

  // Notification Deliveries
  getNotificationDeliveries(limit: number = 100): Observable<NotificationDelivery[]> {
    const params = new HttpParams().set('limit', limit);
    return this.http.get<NotificationDelivery[]>(`${this.apiUrl}/enterprise/notification-deliveries`, { params });
  }
}
