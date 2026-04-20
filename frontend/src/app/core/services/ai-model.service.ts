import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  AIModelCreate,
  AIModelResponse,
  AIModelStatsResponse,
  AIModelUpdate,
} from '../models';

@Injectable({ providedIn: 'root' })
export class AIModelService {
  private http = inject(HttpClient);
  private superadminBase = `${environment.apiUrl}/superadmin/models`;
  private tenantBase = `${environment.apiUrl}/ai-models`;

  /** All models (superadmin global list). */
  list(params: { skip?: number; limit?: number } = {}): Observable<AIModelResponse[]> {
    let httpParams = new HttpParams();
    if (params.skip != null) httpParams = httpParams.set('skip', String(params.skip));
    if (params.limit != null) httpParams = httpParams.set('limit', String(params.limit));
    return this.http.get<AIModelResponse[]>(this.superadminBase, { params: httpParams });
  }

  /** Company-scoped models for pipelines (company_admin; superadmin must pass ``companyId``). */
  listForCompany(companyId?: string | null): Observable<AIModelResponse[]> {
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    return this.http.get<AIModelResponse[]>(this.tenantBase, { params });
  }

  /** คืน 1 รายการเมื่อส่ง `company_id` หรือ N รายการเมื่อไม่ส่ง (ทุก company) */
  create(data: AIModelCreate): Observable<AIModelResponse[]> {
    const body: Record<string, unknown> = {
      name: data.name,
      model_type: data.model_type,
      file_path: data.file_path,
      version: data.version,
      config: data.config,
    };
    if (data.company_id != null && data.company_id !== '') {
      body['company_id'] = data.company_id;
    }
    return this.http.post<AIModelResponse[]>(this.superadminBase, body);
  }

  update(id: string, data: AIModelUpdate): Observable<AIModelResponse> {
    return this.http.put<AIModelResponse>(`${this.superadminBase}/${id}`, data);
  }

  /** Event aggregates for pipelines using this model (tenant ``company_id`` required for superadmin). */
  getStats(modelId: string, companyId: string, days = 30): Observable<AIModelStatsResponse> {
    const params = new HttpParams()
      .set('company_id', companyId)
      .set('days', String(days));
    return this.http.get<AIModelStatsResponse>(`${this.tenantBase}/${modelId}/stats`, { params });
  }
}
