import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { map } from 'rxjs/operators';

import { environment } from '../../../environments/environment';
import { CameraCreate, CameraResponse, CameraUpdate } from '../models';

@Injectable({ providedIn: 'root' })
export class CameraService {
  private http = inject(HttpClient);
  private baseUrl = `${environment.apiUrl}/cameras`;

  list(companyId?: string): Observable<CameraResponse[]> {
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    // API ส่ง CameraListResponse — แปลงเป็น CameraResponse[] เพื่อ backward-compat
    return this.http
      .get<CameraListResponse>(this.baseUrl, { params })
      .pipe(map((r) => r.items));
  }

  /** Paginated list — คืน CameraListResponse พร้อม total count */
  listPaged(
    opts?: { companyId?: string; skip?: number; limit?: number; q?: string; protocol?: string; is_active?: boolean },
  ): Observable<CameraListResponse> {
    let params = new HttpParams();
    if (opts?.companyId) params = params.set('company_id', opts.companyId);
    if (opts?.skip != null) params = params.set('skip', String(opts.skip));
    if (opts?.limit != null) params = params.set('limit', String(opts.limit));
    if (opts?.q) params = params.set('q', opts.q);
    if (opts?.protocol) params = params.set('protocol', opts.protocol);
    if (opts?.is_active != null) params = params.set('is_active', String(opts.is_active));
    return this.http.get<CameraListResponse>(this.baseUrl, { params });
  }


  create(data: CameraCreate): Observable<CameraResponse> {
    return this.http.post<CameraResponse>(this.baseUrl, data);
  }

  getById(id: string, companyId?: string): Observable<CameraResponse> {
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    return this.http.get<CameraResponse>(`${this.baseUrl}/${id}`, { params });
  }

  update(id: string, data: CameraUpdate, companyId?: string): Observable<CameraResponse> {
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    return this.http.put<CameraResponse>(`${this.baseUrl}/${id}`, data, { params });
  }

  delete(id: string, companyId?: string): Observable<void> {
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    return this.http.delete<void>(`${this.baseUrl}/${id}`, { params });
  }

  /** Worker-backed live preview while registering a camera (no pipeline). */
  startPreview(
    body: { stream_url: string; protocol: string },
    companyId?: string,
  ): Observable<{ preview_session_id: string }> {
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    return this.http.post<{ preview_session_id: string }>(
      `${this.baseUrl}/preview/start`,
      body,
      { params },
    );
  }

  /** Upload VOD (mp4/webm/mov) as file-based stream; sets protocol `file` and path under shared volume. */
  uploadStreamFile(
    cameraId: string,
    file: File,
    companyId?: string,
  ): Observable<CameraResponse> {
    const form = new FormData();
    form.append('file', file);
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    return this.http.post<CameraResponse>(
      `${this.baseUrl}/${cameraId}/stream-upload`,
      form,
      { params },
    );
  }

  stopPreview(
    sessionId: string,
    companyId?: string,
  ): Observable<{ stopped: boolean; preview_session_id: string }> {
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    return this.http.post<{ stopped: boolean; preview_session_id: string }>(
      `${this.baseUrl}/preview/${sessionId}/stop`,
      {},
      { params },
    );
  }

  getRecordings(
    cameraId: string,
    date: string,
    companyId?: string,
    opts?: {
      startDateISO?: string;
      endDateISO?: string;
      skip?: number;
      limit?: number;
      /** `db` = จาก events อย่างเดียว ไม่สแกนโฟลเดอร์คลิป (เหมาะสเกลใหญ่) */
      source?: 'all' | 'db' | 'filesystem';
    },
  ): Observable<RecordingListResponse> {
    let params = new HttpParams().set('date', date);
    if (companyId) params = params.set('company_id', companyId);
    if (opts?.startDateISO) params = params.set('start_date', opts.startDateISO);
    if (opts?.endDateISO) params = params.set('end_date', opts.endDateISO);
    if (opts?.skip != null) params = params.set('skip', String(opts.skip));
    if (opts?.limit != null) params = params.set('limit', String(opts.limit));
    if (opts?.source && opts.source !== 'all') params = params.set('source', opts.source);
    return this.http.get<RecordingListResponse>(`${this.baseUrl}/${cameraId}/recordings`, { params });
  }

  /** TCP connectivity check สำหรับ RTSP stream URL (timeout 3s บน backend) */
  ping(cameraId: string, companyId?: string): Observable<CameraPingResult> {
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    return this.http.get<CameraPingResult>(`${this.baseUrl}/${cameraId}/ping`, { params });
  }
}

export type RecordingChunkSource = 'filesystem' | 'event';

export interface RecordingChunk {
  filename: string;
  path: string;
  start_time: string;
  end_time?: string;
  duration_seconds?: number;
  size_bytes?: number;
  source?: RecordingChunkSource;
  event_id?: string | null;
  event_type?: string | null;
  created_at?: string | null;
}

export interface RecordingListResponse {
  items: RecordingChunk[];
  total: number;
}

export interface CameraListResponse {
  items: CameraResponse[];
  total: number;
}

export interface CameraPingResult {
  online: boolean;
  latency_ms: number | null;
  error?: string;
}

