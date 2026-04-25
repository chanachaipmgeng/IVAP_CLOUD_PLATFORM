import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { map } from 'rxjs/operators';
import { environment } from '../../../environments/environment';
import {
  PipelineCreate,
  PipelineHealthResponse,
  PipelineListResponse,
  PipelineResponse,
  PipelineUpdate,
} from '../models';
import { buildCompanyParams } from '../utils/http-params';


@Injectable({ providedIn: 'root' })
export class PipelineService {
  private http = inject(HttpClient);
  private baseUrl = `${environment.apiUrl}/pipelines`;

  list(companyId?: string): Observable<PipelineResponse[]> {
    const params = buildCompanyParams(companyId);
    // API ส่ง PipelineListResponse — แปลงเป็น PipelineResponse[] เพื่อ backward-compat
    return this.http
      .get<PipelineListResponse>(this.baseUrl, { params })
      .pipe(map((r) => r.items));
  }

  /** Paginated list — คืน PipelineListResponse พร้อม total count */
  listPaged(
    opts?: { companyId?: string; skip?: number; limit?: number; q?: string; status?: string; sort_by?: string; sort_dir?: string },
  ): Observable<PipelineListResponse> {
    let params = buildCompanyParams(opts?.companyId);
    if (opts?.skip != null) params = params.set('skip', String(opts.skip));
    if (opts?.limit != null) params = params.set('limit', String(opts.limit));
    if (opts?.q) params = params.set('q', opts.q);
    if (opts?.status) params = params.set('status', opts.status);
    if (opts?.sort_by) params = params.set('sort_by', opts.sort_by);
    if (opts?.sort_dir) params = params.set('sort_dir', opts.sort_dir);
    return this.http.get<PipelineListResponse>(this.baseUrl, { params });
  }


  create(data: PipelineCreate): Observable<PipelineResponse> {
    return this.http.post<PipelineResponse>(this.baseUrl, data);
  }

  getById(id: string, companyId?: string): Observable<PipelineResponse> {
    const params = buildCompanyParams(companyId);
    return this.http.get<PipelineResponse>(`${this.baseUrl}/${id}`, { params });
  }

  getHealth(id: string, companyId?: string): Observable<PipelineHealthResponse> {
    const params = buildCompanyParams(companyId);
    return this.http.get<PipelineHealthResponse>(`${this.baseUrl}/${id}/health`, { params });
  }

  /** Batch health check — fetches health for multiple pipeline IDs in one request (N+1 → 1). */
  getHealthBatch(ids: string[], companyId?: string): Observable<PipelineHealthResponse[]> {
    if (!ids.length) return new Observable(sub => { sub.next([]); sub.complete(); });
    let params = new HttpParams().set('ids', ids.join(','));
    if (companyId) params = params.set('company_id', companyId);
    return this.http.get<PipelineHealthResponse[]>(`${this.baseUrl}/health/batch`, { params });
  }

  update(id: string, data: PipelineUpdate, companyId?: string): Observable<PipelineResponse> {
    const params = buildCompanyParams(companyId);
    return this.http.put<PipelineResponse>(`${this.baseUrl}/${id}`, data, { params });
  }

  start(id: string, companyId?: string): Observable<PipelineResponse> {
    const params = buildCompanyParams(companyId);
    return this.http.post<PipelineResponse>(`${this.baseUrl}/${id}/start`, null, { params });
  }

  stop(id: string, companyId?: string): Observable<PipelineResponse> {
    const params = buildCompanyParams(companyId);
    return this.http.post<PipelineResponse>(`${this.baseUrl}/${id}/stop`, null, { params });
  }

  delete(id: string, companyId?: string): Observable<void> {
    const params = buildCompanyParams(companyId);
    return this.http.delete<void>(`${this.baseUrl}/${id}`, { params });
  }
}
