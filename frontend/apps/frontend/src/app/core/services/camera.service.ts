import { Injectable } from '@angular/core';
import { HttpContext, HttpParams } from '@angular/common/http';
import { BYPASS_CACHE } from '../interceptors/cache.interceptor';
import { Observable } from 'rxjs';
import { map } from 'rxjs/operators';

import { CameraCreate, CameraResponse, CameraUpdate, StreamCredentialStatus, StreamCredentialUpsert } from '../models';
import { buildCompanyParams } from '../utils/http-params';
import { BaseCrudService } from './base-crud.service';

@Injectable({ providedIn: 'root' })
export class CameraService extends BaseCrudService<CameraResponse, CameraCreate, CameraUpdate> {
  protected override endpoint = '/cameras';

  list(companyId?: string): Observable<CameraResponse[]> {
    return this.listPaged({ companyId }).pipe(map((r) => r.items));
  }

  /** Paginated list — คืน CameraListResponse พร้อม total count */
  listPaged(
    opts?: { companyId?: string; skip?: number; limit?: number; q?: string; protocol?: string; is_active?: boolean },
  ): Observable<CameraListResponse> {
    let params = buildCompanyParams(opts?.companyId);
    if (opts?.skip != null) params = params.set('skip', String(opts.skip));
    if (opts?.limit != null) params = params.set('limit', String(opts.limit));
    if (opts?.q) params = params.set('q', opts.q);
    if (opts?.protocol) params = params.set('protocol', opts.protocol);
    if (opts?.is_active != null) params = params.set('is_active', String(opts.is_active));
    return this.http.get<CameraListResponse>(`${this.baseUrl}${this.endpoint}`, { params });
  }

  /** รายละเอียดกล้อง — รองรับ `company_id` สำหรับ superadmin */
  override getById(id: string, companyId?: string): Observable<CameraResponse> {
    const params = buildCompanyParams(companyId);
    return this.http.get<CameraResponse>(`${this.baseUrl}${this.endpoint}/${id}`, { params });
  }

  override update(id: string, data: CameraUpdate, companyId?: string): Observable<CameraResponse> {
    const params = buildCompanyParams(companyId);
    return this.http.put<CameraResponse>(`${this.baseUrl}${this.endpoint}/${id}`, data, { params });
  }

  override delete(id: string, companyId?: string): Observable<void> {
    const params = buildCompanyParams(companyId);
    return this.http.delete<void>(`${this.baseUrl}${this.endpoint}/${id}`, { params });
  }

  /** Worker-backed live preview while registering a camera (no pipeline). */
  startPreview(
    body: { stream_url: string; protocol: string; camera_id?: string },
    companyId?: string,
  ): Observable<{ preview_session_id: string }> {
    const params = buildCompanyParams(companyId);
    return this.http.post<{ preview_session_id: string }>(
      `${this.baseUrl}${this.endpoint}/preview/start`,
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
    const params = buildCompanyParams(companyId);
    return this.http.post<CameraResponse>(
      `${this.baseUrl}${this.endpoint}/${cameraId}/stream-upload`,
      form,
      { params },
    );
  }

  /** Grid card thumbnail — JPEG/PNG captured from live preview. */
  uploadPreviewImage(
    cameraId: string,
    file: Blob,
    companyId?: string,
    filename = 'preview.jpg',
  ): Observable<CameraResponse> {
    const form = new FormData();
    form.append('file', file, filename);
    const params = buildCompanyParams(companyId);
    return this.http.post<CameraResponse>(
      `${this.baseUrl}${this.endpoint}/${cameraId}/preview-image`,
      form,
      { params },
    );
  }

  stopPreview(
    sessionId: string,
    companyId?: string,
  ): Observable<{ stopped: boolean; preview_session_id: string }> {
    const params = buildCompanyParams(companyId);
    return this.http.post<{ stopped: boolean; preview_session_id: string }>(
      `${this.baseUrl}${this.endpoint}/preview/${sessionId}/stop`,
      {},
      { params },
    );
  }

  getPreviewStatus(
    sessionId: string,
    companyId?: string,
  ): Observable<{ preview_session_id: string; status: string; preview_error?: string | null }> {
    const params = buildCompanyParams(companyId);
    return this.http.get<{ preview_session_id: string; status: string; preview_error?: string | null }>(
      `${this.baseUrl}${this.endpoint}/preview/${sessionId}/status`,
      { params, context: new HttpContext().set(BYPASS_CACHE, true) },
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
    return this.http.get<RecordingListResponse>(
      `${this.baseUrl}${this.endpoint}/${cameraId}/recordings`,
      { params },
    );
  }

  /** Stream reachability — persists connectivity on the camera row. */
  ping(cameraId: string, companyId?: string): Observable<CameraPingResult> {
    const params = buildCompanyParams(companyId);
    return this.http.get<CameraPingResult>(`${this.baseUrl}${this.endpoint}/${cameraId}/ping`, { params });
  }

  getStreamCredentialStatus(cameraId: string, companyId?: string): Observable<StreamCredentialStatus> {
    const params = buildCompanyParams(companyId);
    return this.http.get<StreamCredentialStatus>(
      `${this.baseUrl}${this.endpoint}/${cameraId}/stream-credentials`,
      { params },
    );
  }

  upsertStreamCredentials(
    cameraId: string,
    body: StreamCredentialUpsert,
    companyId?: string,
  ): Observable<StreamCredentialStatus> {
    const params = buildCompanyParams(companyId);
    return this.http.put<StreamCredentialStatus>(
      `${this.baseUrl}${this.endpoint}/${cameraId}/stream-credentials`,
      body,
      { params },
    );
  }

  deleteStreamCredentials(cameraId: string, companyId?: string): Observable<void> {
    const params = buildCompanyParams(companyId);
    return this.http.delete<void>(
      `${this.baseUrl}${this.endpoint}/${cameraId}/stream-credentials`,
      { params },
    );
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
