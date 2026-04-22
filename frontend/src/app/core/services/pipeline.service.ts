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


@Injectable({ providedIn: 'root' })
export class PipelineService {
  private http = inject(HttpClient);
  private baseUrl = `${environment.apiUrl}/pipelines`;

  list(companyId?: string): Observable<PipelineResponse[]> {
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    // API ส่ง PipelineListResponse — แปลงเป็น PipelineResponse[] เพื่อ backward-compat
    return this.http
      .get<PipelineListResponse>(this.baseUrl, { params })
      .pipe(map((r) => r.items));
  }

  /** Paginated list — คืน PipelineListResponse พร้อม total count */
  listPaged(
    opts?: { companyId?: string; skip?: number; limit?: number; q?: string; status?: string; sort_by?: string; sort_dir?: string },
  ): Observable<PipelineListResponse> {
    let params = new HttpParams();
    if (opts?.companyId) params = params.set('company_id', opts.companyId);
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
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    return this.http.get<PipelineResponse>(`${this.baseUrl}/${id}`, { params });
  }

  getHealth(id: string, companyId?: string): Observable<PipelineHealthResponse> {
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    return this.http.get<PipelineHealthResponse>(`${this.baseUrl}/${id}/health`, { params });
  }

  update(id: string, data: PipelineUpdate, companyId?: string): Observable<PipelineResponse> {
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    return this.http.put<PipelineResponse>(`${this.baseUrl}/${id}`, data, { params });
  }

  start(id: string, companyId?: string): Observable<PipelineResponse> {
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    return this.http.post<PipelineResponse>(`${this.baseUrl}/${id}/start`, null, { params });
  }

  stop(id: string, companyId?: string): Observable<PipelineResponse> {
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    return this.http.post<PipelineResponse>(`${this.baseUrl}/${id}/stop`, null, { params });
  }

  delete(id: string, companyId?: string): Observable<void> {
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    return this.http.delete<void>(`${this.baseUrl}/${id}`, { params });
  }
}

