import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  DataExportJobCreate,
  DataExportJobResponse,
  IntegrationEndpointResponse,
  IntegrationEndpointUpsert,
  IntegrationTemplateResponse,
  IntegrationDeliveryResponse,
  IntegrationBulkRetryResponse,
  IntegrationPreviewResponse,
  IntegrationSendTestResponse,
  SavedViewCreate,
  SavedViewResponse,
  SsoProviderCreate,
  SsoProviderResponse,
  SsoProviderUpdate,
  RbacMeResponse,
  TenantRoleResponse,
  PermissionCatalogResponse,
  TenantRoleCreate,
  TenantRoleUpdate,
  UserRoleAssignmentUpdate,
  UserRoleAssignmentResponse,
  WorkerNodeResponse,
} from '../models/enterprise.model';
import { buildCompanyParams } from '../utils/http-params';

@Injectable({ providedIn: 'root' })
export class EnterpriseService {
  private http = inject(HttpClient);
  private baseUrl = `${environment.apiUrl}/enterprise`;

  listSavedViews(pageKey?: string, companyId?: string): Observable<SavedViewResponse[]> {
    let params = buildCompanyParams(companyId);
    if (pageKey) params = params.set('page_key', pageKey);
    return this.http.get<SavedViewResponse[]>(`${this.baseUrl}/saved-views`, { params });
  }

  createSavedView(body: SavedViewCreate, companyId?: string): Observable<SavedViewResponse> {
    const params = buildCompanyParams(companyId);
    return this.http.post<SavedViewResponse>(`${this.baseUrl}/saved-views`, body, { params });
  }

  deleteSavedView(viewId: string, companyId?: string): Observable<void> {
    const params = buildCompanyParams(companyId);
    return this.http.delete<void>(`${this.baseUrl}/saved-views/${viewId}`, { params });
  }

  listExportJobs(companyId?: string, limit = 50): Observable<DataExportJobResponse[]> {
    let params = buildCompanyParams(companyId);
    params = params.set('limit', String(limit));
    return this.http.get<DataExportJobResponse[]>(`${this.baseUrl}/export-jobs`, { params });
  }

  createExportJob(body: DataExportJobCreate, companyId?: string): Observable<DataExportJobResponse> {
    const params = buildCompanyParams(companyId);
    return this.http.post<DataExportJobResponse>(`${this.baseUrl}/export-jobs`, body, { params });
  }

  listIntegrationTemplates(companyId?: string): Observable<IntegrationTemplateResponse[]> {
    const params = buildCompanyParams(companyId);
    return this.http.get<IntegrationTemplateResponse[]>(`${this.baseUrl}/integrations/templates`, { params });
  }

  listIntegrations(includeDisabled = true, companyId?: string): Observable<IntegrationEndpointResponse[]> {
    const params = buildCompanyParams(companyId).set('include_disabled', String(includeDisabled));
    return this.http.get<IntegrationEndpointResponse[]>(`${this.baseUrl}/integrations`, { params });
  }

  getIntegration(id: string, companyId?: string): Observable<IntegrationEndpointResponse> {
    const params = buildCompanyParams(companyId);
    return this.http.get<IntegrationEndpointResponse>(`${this.baseUrl}/integrations/${id}`, { params });
  }

  createIntegration(body: IntegrationEndpointUpsert, companyId?: string): Observable<IntegrationEndpointResponse> {
    const params = buildCompanyParams(companyId);
    return this.http.post<IntegrationEndpointResponse>(`${this.baseUrl}/integrations`, body, { params });
  }

  updateIntegration(
    id: string,
    body: Partial<IntegrationEndpointUpsert>,
    companyId?: string,
  ): Observable<IntegrationEndpointResponse> {
    const params = buildCompanyParams(companyId);
    return this.http.patch<IntegrationEndpointResponse>(`${this.baseUrl}/integrations/${id}`, body, { params });
  }

  deleteIntegration(id: string, companyId?: string): Observable<void> {
    const params = buildCompanyParams(companyId);
    return this.http.delete<void>(`${this.baseUrl}/integrations/${id}`, { params });
  }

  previewIntegration(id: string, eventId?: string, companyId?: string): Observable<IntegrationPreviewResponse> {
    const params = buildCompanyParams(companyId);
    return this.http.post<IntegrationPreviewResponse>(
      `${this.baseUrl}/integrations/${id}/preview`,
      { event_id: eventId ?? null },
      { params },
    );
  }

  sendIntegrationTest(id: string, eventId?: string, companyId?: string): Observable<IntegrationSendTestResponse> {
    const params = buildCompanyParams(companyId);
    return this.http.post<IntegrationSendTestResponse>(
      `${this.baseUrl}/integrations/${id}/test-send`,
      { event_id: eventId ?? null },
      { params },
    );
  }

  listIntegrationDeliveries(
    opts?: {
      companyId?: string;
      integrationId?: string;
      status?: string;
      limit?: number;
    },
  ): Observable<IntegrationDeliveryResponse[]> {
    let params = buildCompanyParams(opts?.companyId);
    if (opts?.integrationId) params = params.set('integration_id', opts.integrationId);
    if (opts?.status) params = params.set('status', opts.status);
    params = params.set('limit', String(opts?.limit ?? 100));
    return this.http.get<IntegrationDeliveryResponse[]>(`${this.baseUrl}/integrations/deliveries`, { params });
  }

  retryIntegrationDelivery(deliveryId: string, companyId?: string): Observable<IntegrationDeliveryResponse> {
    const params = buildCompanyParams(companyId);
    return this.http.post<IntegrationDeliveryResponse>(
      `${this.baseUrl}/integrations/deliveries/${deliveryId}/retry`,
      {},
      { params },
    );
  }

  retryIntegrationDeliveriesBulk(
    opts?: {
      companyId?: string;
      integrationId?: string;
      status?: string;
      limit?: number;
    },
  ): Observable<IntegrationBulkRetryResponse> {
    let params = buildCompanyParams(opts?.companyId);
    if (opts?.integrationId) params = params.set('integration_id', opts.integrationId);
    if (opts?.status) params = params.set('status', opts.status);
    params = params.set('limit', String(opts?.limit ?? 100));
    return this.http.post<IntegrationBulkRetryResponse>(
      `${this.baseUrl}/integrations/deliveries/retry-bulk`,
      {},
      { params },
    );
  }

  listWorkerNodes(sync = true): Observable<WorkerNodeResponse[]> {
    return this.http.get<WorkerNodeResponse[]>(`${this.baseUrl}/worker-nodes`, {
      params: { sync: String(sync) },
    });
  }

  listSsoProviders(companyId?: string): Observable<SsoProviderResponse[]> {
    const params = buildCompanyParams(companyId);
    return this.http.get<SsoProviderResponse[]>(`${this.baseUrl}/sso-providers`, { params });
  }

  createSsoProvider(body: SsoProviderCreate, companyId?: string): Observable<SsoProviderResponse> {
    const params = buildCompanyParams(companyId);
    return this.http.post<SsoProviderResponse>(`${this.baseUrl}/sso-providers`, body, { params });
  }

  updateSsoProvider(
    providerId: string,
    body: SsoProviderUpdate,
    companyId?: string,
  ): Observable<SsoProviderResponse> {
    const params = buildCompanyParams(companyId);
    return this.http.put<SsoProviderResponse>(`${this.baseUrl}/sso-providers/${providerId}`, body, { params });
  }

  deleteSsoProvider(providerId: string, companyId?: string): Observable<void> {
    const params = buildCompanyParams(companyId);
    return this.http.delete<void>(`${this.baseUrl}/sso-providers/${providerId}`, { params });
  }

  getRbacMe(): Observable<RbacMeResponse> {
    return this.http.get<RbacMeResponse>(`${this.baseUrl}/rbac/me`);
  }

  listTenantRoles(companyId?: string): Observable<TenantRoleResponse[]> {
    const params = buildCompanyParams(companyId);
    return this.http.get<TenantRoleResponse[]>(`${this.baseUrl}/rbac/roles`, { params });
  }

  listRbacPermissions(): Observable<PermissionCatalogResponse> {
    return this.http.get<PermissionCatalogResponse>(`${this.baseUrl}/rbac/permissions`);
  }

  createTenantRole(body: TenantRoleCreate, companyId?: string): Observable<TenantRoleResponse> {
    const params = buildCompanyParams(companyId);
    return this.http.post<TenantRoleResponse>(`${this.baseUrl}/rbac/roles`, body, { params });
  }

  updateTenantRole(
    roleId: string,
    body: TenantRoleUpdate,
    companyId?: string,
  ): Observable<TenantRoleResponse> {
    const params = buildCompanyParams(companyId);
    return this.http.put<TenantRoleResponse>(`${this.baseUrl}/rbac/roles/${roleId}`, body, { params });
  }

  deleteTenantRole(roleId: string, companyId?: string): Observable<void> {
    const params = buildCompanyParams(companyId);
    return this.http.delete<void>(`${this.baseUrl}/rbac/roles/${roleId}`, { params });
  }

  assignUserRole(
    userId: string,
    body: UserRoleAssignmentUpdate,
    companyId?: string,
  ): Observable<UserRoleAssignmentResponse> {
    const params = buildCompanyParams(companyId);
    return this.http.put<UserRoleAssignmentResponse>(
      `${this.baseUrl}/rbac/users/${userId}/assignment`,
      body,
      { params },
    );
  }

  getUserRoleAssignment(
    userId: string,
    companyId?: string,
  ): Observable<UserRoleAssignmentResponse> {
    const params = buildCompanyParams(companyId);
    return this.http.get<UserRoleAssignmentResponse>(
      `${this.baseUrl}/rbac/users/${userId}/assignment`,
      { params },
    );
  }
}
