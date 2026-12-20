import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpContext, HttpParams } from '@angular/common/http';
import { BYPASS_CACHE } from '../interceptors/cache.interceptor';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  AIModelCreate,
  AIModelListItem,
  AIModelResponse,
  AIModelRollbackRequest,
  AIModelStatsResponse,
  AIModelUpdate,
  AIModelUploadWeightResponse,
  AIModelVersionCompareResponse,
  AIModelVersionsResponse,
  ModelEvaluation,
  ModelEvaluationList,
} from '../models';

/** เรียก API ภายใต้ ``/ai-models`` พร้อม ``company_id`` เมื่อเป็น superadmin */
export interface AiModelTenantApiOptions {
  tenantApi: boolean;
  companyId?: string | null;
}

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
  listForCompany(companyId?: string | null): Observable<AIModelListItem[]> {
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    return this.http.get<AIModelListItem[]>(this.tenantBase, { params });
  }

  /** คืน 1 รายการเมื่อส่ง `company_id` หรือ N รายการเมื่อไม่ส่ง (ทุก company) */
  create(data: AIModelCreate): Observable<AIModelResponse[]> {
    const body: Record<string, unknown> = {
      name: data.name,
      model_type: data.model_type,
      file_path: data.file_path,
      version: data.version,
      algorithm_code: data.algorithm_code,
      config: data.config,
    };
    if (data.company_id != null && data.company_id !== '') {
      body['company_id'] = data.company_id;
    }
    return this.http.post<AIModelResponse[]>(this.superadminBase, body);
  }

  update(id: string, data: AIModelUpdate, opts?: AiModelTenantApiOptions): Observable<AIModelResponse> {
    if (opts?.tenantApi) {
      let params = new HttpParams();
      if (opts.companyId) params = params.set('company_id', opts.companyId);
      return this.http.put<AIModelResponse>(`${this.tenantBase}/${id}`, data, { params });
    }
    return this.http.put<AIModelResponse>(`${this.superadminBase}/${id}`, data);
  }

  getVersions(modelId: string, opts?: AiModelTenantApiOptions): Observable<AIModelVersionsResponse> {
    if (opts?.tenantApi) {
      let params = new HttpParams();
      if (opts.companyId) params = params.set('company_id', opts.companyId);
      return this.http.get<AIModelVersionsResponse>(`${this.tenantBase}/${modelId}/versions`, { params });
    }
    return this.http.get<AIModelVersionsResponse>(`${this.superadminBase}/${modelId}/versions`);
  }

  compareVersions(
    modelId: string,
    opts?: AiModelTenantApiOptions,
  ): Observable<AIModelVersionCompareResponse> {
    if (opts?.tenantApi) {
      let params = new HttpParams();
      if (opts.companyId) params = params.set('company_id', opts.companyId);
      return this.http.post<AIModelVersionCompareResponse>(
        `${this.tenantBase}/${modelId}/versions/compare`,
        {},
        { params },
      );
    }
    return this.http.post<AIModelVersionCompareResponse>(
      `${this.tenantBase}/${modelId}/versions/compare`,
      {},
    );
  }

  /** Rollback น้ำหนักกลับไป version เดิม — optional restart pipelines */
  rollback(
    modelId: string,
    body: AIModelRollbackRequest,
    opts?: AiModelTenantApiOptions,
  ): Observable<AIModelResponse> {
    if (opts?.tenantApi) {
      let params = new HttpParams();
      if (opts.companyId) params = params.set('company_id', opts.companyId);
      return this.http.post<AIModelResponse>(`${this.tenantBase}/${modelId}/rollback`, body, { params });
    }
    return this.http.post<AIModelResponse>(`${this.superadminBase}/${modelId}/rollback`, body);
  }

  /** อัปโหลดน้ำหนัก — ชื่อไฟล์มี UUID ไม่ทับของเดิม */
  uploadWeight(file: File, opts?: AiModelTenantApiOptions): Observable<AIModelUploadWeightResponse> {
    const body = new FormData();
    body.append('file', file, file.name);
    if (opts?.tenantApi) {
      let params = new HttpParams();
      if (opts.companyId) params = params.set('company_id', opts.companyId);
      return this.http.post<AIModelUploadWeightResponse>(`${this.tenantBase}/upload-weight`, body, { params });
    }
    return this.http.post<AIModelUploadWeightResponse>(
      `${environment.apiUrl}/superadmin/models/upload-weight`,
      body,
    );
  }

  /** Event aggregates for pipelines using this model (tenant ``company_id`` required for superadmin). */
  evaluate(
    modelId: string,
    body: { dataset_id: string; dataset_version_id?: string | null; split?: string },
    companyId?: string,
  ): Observable<ModelEvaluation> {
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    return this.http.post<ModelEvaluation>(`${this.tenantBase}/${modelId}/evaluate`, body, { params });
  }

  listEvaluations(modelId: string, companyId?: string): Observable<ModelEvaluationList> {
    let params = new HttpParams();
    if (companyId) params = params.set('company_id', companyId);
    return this.http.get<ModelEvaluationList>(`${this.tenantBase}/${modelId}/evaluations`, {
      params,
      context: new HttpContext().set(BYPASS_CACHE, true),
    });
  }

  getStats(modelId: string, companyId: string, days = 30): Observable<AIModelStatsResponse> {
    const params = new HttpParams()
      .set('company_id', companyId)
      .set('days', String(days));
    return this.http.get<AIModelStatsResponse>(`${this.tenantBase}/${modelId}/stats`, { params });
  }
}
