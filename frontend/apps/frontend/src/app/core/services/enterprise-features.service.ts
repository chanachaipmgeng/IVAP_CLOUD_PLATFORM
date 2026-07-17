import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  DataExportJobCreate,
  DataExportJobResponse,
} from '../models/enterprise.model';

export interface DriftAlert {
  id: string;
  company_id: string;
  pipeline_id: string | null;
  camera_id?: string | null;
  ai_model_id?: string | null;
  alert_type: string;
  metric?: string | null;
  baseline_value?: number | null;
  current_value?: number | null;
  kl_divergence?: number | null;
  severity: string;
  status: string;
  acknowledged_by?: string | null;
  acknowledged_at?: string | null;
  created_at: string;
}

export interface DriftAlertListResponse {
  items: DriftAlert[];
  total: number;
}

export interface CameraHealth {
  camera_id: string;
  name?: string | null;
  avg_fps?: number | null;
  avg_confidence?: number | null;
  blur_score?: number | null;
  brightness?: number | null;
  frame_count?: number | null;
  event_count?: number | null;
  last_event_ts?: string | null;
}

export interface NotificationDelivery {
  id: string;
  company_id: string;
  event_id?: string | null;
  channel: string;
  status: string;
  latency_ms?: number | null;
  error_detail?: string | null;
  detail?: Record<string, unknown> | null;
  created_at: string;
}

@Injectable({ providedIn: 'root' })
export class EnterpriseFeaturesService {
  private http = inject(HttpClient);
  private apiUrl = environment.apiUrl;

  getDriftAlerts(skip = 0, limit = 50): Observable<DriftAlertListResponse> {
    const params = new HttpParams().set('skip', skip).set('limit', limit);
    return this.http.get<DriftAlertListResponse>(`${this.apiUrl}/drift-alerts`, { params });
  }

  acknowledgeDriftAlert(id: string): Observable<DriftAlert> {
    return this.http.put<DriftAlert>(`${this.apiUrl}/drift-alerts/${id}/acknowledge`, {});
  }

  resolveDriftAlert(id: string): Observable<DriftAlert> {
    return this.http.put<DriftAlert>(`${this.apiUrl}/drift-alerts/${id}/resolve`, {});
  }

  getCameraHealth(hours = 24): Observable<CameraHealth[]> {
    const params = new HttpParams().set('hours', hours);
    return this.http.get<CameraHealth[]>(`${this.apiUrl}/dashboard/camera-health`, { params });
  }

  getDataExportJobs(limit = 50): Observable<DataExportJobResponse[]> {
    const params = new HttpParams().set('limit', limit);
    return this.http.get<DataExportJobResponse[]>(`${this.apiUrl}/enterprise/export-jobs`, {
      params,
    });
  }

  createDataExportJob(
    exportType: string,
    filter?: Record<string, unknown> | null,
  ): Observable<DataExportJobResponse> {
    const body: DataExportJobCreate = {
      export_type: exportType,
      filter: filter ?? null,
    };
    return this.http.post<DataExportJobResponse>(`${this.apiUrl}/enterprise/export-jobs`, body);
  }

  getNotificationDeliveries(limit = 100): Observable<NotificationDelivery[]> {
    const params = new HttpParams().set('limit', limit);
    return this.http.get<NotificationDelivery[]>(
      `${this.apiUrl}/enterprise/notification-deliveries`,
      { params },
    );
  }
}
