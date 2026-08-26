import { Injectable } from '@angular/core';
import { HttpContext, HttpParams } from '@angular/common/http';
import { Observable, of } from 'rxjs';
import { map } from 'rxjs/operators';

import {
  PipelineBulkActionResponse,
  PipelineCreate,
  PipelineHealthResponse,
  PipelineListResponse,
  PipelineResponse,
  PipelineUpdate,
} from '../models';
import { BYPASS_CACHE } from '../interceptors/cache.interceptor';
import { buildCompanyParams } from '../utils/http-params';
import { BaseCrudService } from './base-crud.service';

/** Platform pipeline preset summary (GET /pipelines/presets). */
export interface PipelinePreset {
  preset_code: string;
  name: string;
  description?: string;
  /** False when required catalog models are not provisioned yet (e.g. Plus). */
  catalog_ready?: boolean;
  models_required?: { catalog_key: string; cascade_role?: string }[];
  [key: string]: unknown;
}

@Injectable({ providedIn: 'root' })
export class PipelineService extends BaseCrudService<PipelineResponse, PipelineCreate, PipelineUpdate> {
  protected override endpoint = '/pipelines';

  list(companyId?: string): Observable<PipelineResponse[]> {
    return this.listPaged({ companyId }).pipe(map((r) => r.items));
  }

  getPresets(): Observable<PipelinePreset[]> {
    return this.http.get<PipelinePreset[]>(`${this.baseUrl}${this.endpoint}/presets`);
  }

  createFromPreset(data: { preset_code: string; camera_id: string; name?: string }, companyId?: string): Observable<PipelineResponse> {
    const params = buildCompanyParams(companyId);
    return this.http.post<PipelineResponse>(`${this.baseUrl}${this.endpoint}/from-preset`, data, { params });
  }

  /** Paginated list — คืน PipelineListResponse พร้อม total count */
  listPaged(
    opts?: {
      companyId?: string;
      skip?: number;
      limit?: number;
      q?: string;
      status?: string;
      camera_id?: string;
      location_id?: string;
      has_roi?: boolean;
      has_schedule?: boolean;
      sort_by?: string;
      sort_dir?: string;
    },
  ): Observable<PipelineListResponse> {
    let params = buildCompanyParams(opts?.companyId);
    if (opts?.skip != null) params = params.set('skip', String(opts.skip));
    if (opts?.limit != null) params = params.set('limit', String(opts.limit));
    if (opts?.q) params = params.set('q', opts.q);
    if (opts?.status) params = params.set('status', opts.status);
    if (opts?.camera_id) params = params.set('camera_id', opts.camera_id);
    if (opts?.location_id) params = params.set('location_id', opts.location_id);
    if (opts?.has_roi != null) params = params.set('has_roi', String(opts.has_roi));
    if (opts?.has_schedule != null) params = params.set('has_schedule', String(opts.has_schedule));
    if (opts?.sort_by) params = params.set('sort_by', opts.sort_by);
    if (opts?.sort_dir) params = params.set('sort_dir', opts.sort_dir);
    return this.http.get<PipelineListResponse>(`${this.baseUrl}${this.endpoint}`, { params });
  }

  override getById(id: string, companyId?: string): Observable<PipelineResponse> {
    const params = buildCompanyParams(companyId);
    return this.http.get<PipelineResponse>(`${this.baseUrl}${this.endpoint}/${id}`, { params });
  }

  getHealth(id: string, companyId?: string): Observable<PipelineHealthResponse> {
    const params = buildCompanyParams(companyId);
    // Must never be cached — UI polls every 3s while waiting for worker ready.
    return this.http.get<PipelineHealthResponse>(`${this.baseUrl}${this.endpoint}/${id}/health`, {
      params,
      context: new HttpContext().set(BYPASS_CACHE, true),
    });
  }

  /** Batch health check — fetches health for multiple pipeline IDs in one request (N+1 → 1). */
  getHealthBatch(ids: string[], companyId?: string): Observable<PipelineHealthResponse[]> {
    if (!ids.length) return of([]);
    let params = new HttpParams().set('ids', ids.join(','));
    if (companyId) params = params.set('company_id', companyId);
    return this.http.get<PipelineHealthResponse[]>(`${this.baseUrl}${this.endpoint}/health/batch`, {
      params,
      context: new HttpContext().set(BYPASS_CACHE, true),
    });
  }

  override update(id: string, data: PipelineUpdate, companyId?: string): Observable<PipelineResponse> {
    const params = buildCompanyParams(companyId);
    return this.http.put<PipelineResponse>(`${this.baseUrl}${this.endpoint}/${id}`, data, { params });
  }

  start(id: string, companyId?: string): Observable<PipelineResponse> {
    const params = buildCompanyParams(companyId);
    return this.http.post<PipelineResponse>(`${this.baseUrl}${this.endpoint}/${id}/start`, null, { params });
  }

  stop(id: string, companyId?: string): Observable<PipelineResponse> {
    const params = buildCompanyParams(companyId);
    return this.http.post<PipelineResponse>(`${this.baseUrl}${this.endpoint}/${id}/stop`, null, { params });
  }

  duplicate(id: string, companyId?: string): Observable<PipelineResponse> {
    const params = buildCompanyParams(companyId);
    return this.http.post<PipelineResponse>(
      `${this.baseUrl}${this.endpoint}/${id}/duplicate`,
      null,
      { params },
    );
  }

  bulkStart(ids: string[], companyId?: string): Observable<PipelineBulkActionResponse> {
    return this.bulkAction('bulk-start', ids, companyId);
  }

  bulkStop(ids: string[], companyId?: string): Observable<PipelineBulkActionResponse> {
    return this.bulkAction('bulk-stop', ids, companyId);
  }

  bulkDelete(ids: string[], companyId?: string): Observable<PipelineBulkActionResponse> {
    return this.bulkAction('bulk-delete', ids, companyId);
  }

  private bulkAction(
    path: 'bulk-start' | 'bulk-stop' | 'bulk-delete',
    ids: string[],
    companyId?: string,
  ): Observable<PipelineBulkActionResponse> {
    const params = buildCompanyParams(companyId);
    return this.http.post<PipelineBulkActionResponse>(
      `${this.baseUrl}${this.endpoint}/${path}`,
      { pipeline_ids: ids },
      { params },
    );
  }

  override delete(id: string, companyId?: string): Observable<void> {
    const params = buildCompanyParams(companyId);
    return this.http.delete<void>(`${this.baseUrl}${this.endpoint}/${id}`, { params });
  }
}
