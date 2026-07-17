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

/** กระจายเหตุการณ์ตามวันในสัปดาห์ (0=อาทิตย์ … 6=เสาร์, UTC) × ชั่วโมง — สำหรับ heatmap */
export interface EventsByDowHour {
  dow: number;
  hour: number;
  count: number;
}

/** รายวัน × ประเภทเหตุการณ์ — สำหรับ stacked area chart */
export interface EventsByDayAndType {
  date: string;
  event_type: string;
  count: number;
}

/** Top-N camera ranked by event count */
export interface TopCamera {
  camera_id: string;
  camera_name: string;
  count: number;
}

/** Top-N pipeline ranked by event count */
export interface TopPipeline {
  pipeline_id: string;
  camera_name: string;
  pipeline_name?: string | null;
  model_name?: string | null;
  count: number;
}

/** Detection label counts from payload.detections[] */
export interface DetectionLabelCount {
  label: string;
  count: number;
}

/** Hourly event distribution (0-23) */
export interface HourlyDistribution {
  hour: number;
  count: number;
}

/** Single cell in spatial heatmap grid */
export interface SpatialCell {
  col: number;
  row: number;
  count: number;
}

/** Response from /dashboard/spatial-heatmap */
export interface SpatialHeatmapResponse {
  grid_size: number;
  cells: SpatialCell[];
  max_count: number;
}

/** Camera dwell time stats */
export interface DwellTimeCamera {
  camera_id: string;
  camera_name: string;
  avg_dwell_seconds: number;
  total_dwell_seconds: number;
  sessions: number;
}

/** Response from /dashboard/dwell-time */
export interface DwellTimeResponse {
  cameras: DwellTimeCamera[];
}

export interface DashboardFilterOptions {
  company_id?: string;
  days?: number;
  /** ช่วงวันสำหรับ events-by-type (ค่าเริ่ม = days) — หน้า home ใช้ 7 + 30 */
  type_days?: number;
  start_date?: string;
  end_date?: string;
  pipeline_id?: string;
  camera_id?: string;
  /** IANA timezone สำหรับ heatmap dow×hour (เช่น Asia/Bangkok) */
  heatmap_timezone?: string;
}

/** ผลรวมจาก GET /dashboard/aggregates */
export interface DashboardAggregatesResponse {
  summary: DashboardSummary;
  events_by_day: EventsByDay[];
  events_by_type: EventsByType[];
  events_by_status: EventsByStatus[];
  events_by_dow_hour: EventsByDowHour[];
  /** รายวัน × ประเภท — stacked area chart */
  events_by_day_and_type?: EventsByDayAndType[];
  /** Top-N cameras by event count */
  top_cameras?: TopCamera[];
  /** Top-N pipelines by event count */
  top_pipelines?: TopPipeline[];
  /** 24-hour event distribution */
  hourly_distribution?: HourlyDistribution[];
  /** Top detection labels from event payloads (helmet, head, person, …) */
  detections_by_label?: DetectionLabelCount[];
  /** timezone ที่ API ใช้จริงหลัง validate (heatmap) */
  events_heatmap_timezone?: string;
}

@Injectable({ providedIn: 'root' })
export class DashboardService {
  private http = inject(HttpClient);
  private baseUrl = `${environment.apiUrl}/dashboard`;

  private _buildParams(opts?: DashboardFilterOptions): HttpParams {
    let params = new HttpParams();
    if (!opts) return params;
    if (opts.company_id) params = params.set('company_id', opts.company_id);
    if (opts.days !== undefined) params = params.set('days', String(opts.days));
    if (opts.type_days !== undefined) params = params.set('type_days', String(opts.type_days));
    if (opts.start_date) params = params.set('start_date', opts.start_date);
    if (opts.end_date) params = params.set('end_date', opts.end_date);
    if (opts.pipeline_id) params = params.set('pipeline_id', opts.pipeline_id);
    if (opts.camera_id) params = params.set('camera_id', opts.camera_id);
    if (opts.heatmap_timezone) params = params.set('heatmap_timezone', opts.heatmap_timezone);
    return params;
  }

  /** รวม summary + กราฟ 3 ชุด (แคชสั้นฝั่ง API); หน้า home ส่ง type_days แยกจาก days */
  getAggregates(
    companyId?: string,
    opts?: DashboardFilterOptions,
  ): Observable<DashboardAggregatesResponse> {
    const params = this._buildParams({ company_id: companyId, ...opts });
    return this.http.get<DashboardAggregatesResponse>(`${this.baseUrl}/aggregates`, { params });
  }

  getSummary(companyId?: string, filters?: DashboardFilterOptions): Observable<DashboardSummary> {
    const params = this._buildParams({ company_id: companyId, ...filters });
    return this.http.get<DashboardSummary>(`${this.baseUrl}/summary`, { params });
  }

  getEventsByDay(days = 7, companyId?: string, filters?: DashboardFilterOptions): Observable<EventsByDay[]> {
    const params = this._buildParams({ days, company_id: companyId, ...filters });
    return this.http.get<EventsByDay[]>(`${this.baseUrl}/events-by-day`, { params });
  }

  getEventsByType(days = 30, companyId?: string, filters?: DashboardFilterOptions): Observable<EventsByType[]> {
    const params = this._buildParams({ days, company_id: companyId, ...filters });
    return this.http.get<EventsByType[]>(`${this.baseUrl}/events-by-type`, { params });
  }

  getEventsByStatus(companyId?: string, filters?: DashboardFilterOptions): Observable<EventsByStatus[]> {
    const params = this._buildParams({ company_id: companyId, ...filters });
    return this.http.get<EventsByStatus[]>(`${this.baseUrl}/events-by-status`, { params });
  }

  getSpatialHeatmap(opts?: DashboardFilterOptions & { grid_size?: number }): Observable<SpatialHeatmapResponse> {
    let params = this._buildParams(opts);
    if (opts?.grid_size) params = params.set('grid_size', String(opts.grid_size));
    return this.http.get<SpatialHeatmapResponse>(`${this.baseUrl}/spatial-heatmap`, { params });
  }

  getDwellTime(opts?: DashboardFilterOptions): Observable<DwellTimeResponse> {
    const params = this._buildParams(opts);
    return this.http.get<DwellTimeResponse>(`${this.baseUrl}/dwell-time`, { params });
  }
}
