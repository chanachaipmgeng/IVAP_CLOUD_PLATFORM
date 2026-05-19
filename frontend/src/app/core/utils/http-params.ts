import { HttpParams } from '@angular/common/http';

import type { EventFilter, FaceEventFilter } from '../models';

/**
 * Build an `HttpParams` instance with the optional `company_id` query
 * parameter already set when provided.  This removes the boilerplate
 * pattern that is repeated ~20 times across services.
 *
 * @example
 * ```ts
 * const params = buildCompanyParams(companyId);
 * return this.http.get<T>(url, { params });
 * ```
 */
export function buildCompanyParams(companyId?: string | null, base?: HttpParams): HttpParams {
  let params = base ?? new HttpParams();
  if (companyId) {
    params = params.set('company_id', companyId);
  }
  return params;
}

/** Query string สำหรับ `GET /events` — ใช้ร่วม `EventService.list` / `listFaces` */
export function buildEventFilterParams(filters: EventFilter): HttpParams {
  let params = new HttpParams();
  if (filters.company_id) params = params.set('company_id', filters.company_id);
  if (filters.pipeline_id) params = params.set('pipeline_id', filters.pipeline_id);
  if (filters.camera_id) params = params.set('camera_id', filters.camera_id);
  if (filters.event_type) params = params.set('event_type', filters.event_type);
  if (filters.status) params = params.set('status', filters.status);
  if (filters.start_date) params = params.set('start_date', filters.start_date);
  if (filters.end_date) params = params.set('end_date', filters.end_date);
  if (filters.q?.trim()) params = params.set('q', filters.q.trim());
  if (filters.skip != null) params = params.set('skip', String(filters.skip));
  if (filters.limit != null) params = params.set('limit', String(filters.limit));
  return params;
}

/** Query string สำหรับ `GET /events/faces` */
export function buildFaceEventFilterParams(filters: FaceEventFilter): HttpParams {
  let params = new HttpParams();
  if (filters.company_id) params = params.set('company_id', filters.company_id);
  if (filters.pipeline_id) params = params.set('pipeline_id', filters.pipeline_id);
  if (filters.camera_id) params = params.set('camera_id', filters.camera_id);
  if (filters.status) params = params.set('status', filters.status);
  if (filters.start_date) params = params.set('start_date', filters.start_date);
  if (filters.end_date) params = params.set('end_date', filters.end_date);
  if (filters.q?.trim()) params = params.set('q', filters.q.trim());
  if (filters.skip != null) params = params.set('skip', String(filters.skip));
  if (filters.limit != null) params = params.set('limit', String(filters.limit));
  return params;
}
