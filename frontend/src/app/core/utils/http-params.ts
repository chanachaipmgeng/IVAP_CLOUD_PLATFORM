import { HttpParams } from '@angular/common/http';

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
