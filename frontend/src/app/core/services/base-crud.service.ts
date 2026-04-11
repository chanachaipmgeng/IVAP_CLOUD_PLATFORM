import { inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable, map } from 'rxjs';
import { environment } from '../../../environments/environment';

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  size: number;
  total_pages: number;
  has_next: boolean;
  has_prev: boolean;
}

/**
 * Generic base CRUD service.  Extend and set ``endpoint`` to get
 * ``getAll``, ``getById``, ``create``, ``update``, ``delete`` out of
 * the box.
 *
 * @example
 * ```ts
 * @Injectable({ providedIn: 'root' })
 * export class LocationService extends BaseCrudService<Location> {
 *   endpoint = '/locations';
 * }
 * ```
 */
export abstract class BaseCrudService<T, TCreate = Partial<T>, TUpdate = Partial<T>> {
  protected http = inject(HttpClient);
  protected baseUrl = environment.apiUrl;

  protected abstract endpoint: string;

  getAll(filters?: Record<string, any>): Observable<PaginatedResponse<T>> {
    let params = new HttpParams();
    if (filters) {
      Object.entries(filters).forEach(([k, v]) => {
        if (v !== null && v !== undefined && v !== '') {
          params = params.set(k, String(v));
        }
      });
    }
    return this.http.get<PaginatedResponse<T>>(`${this.baseUrl}${this.endpoint}`, { params });
  }

  getById(id: string): Observable<T> {
    return this.http.get<T>(`${this.baseUrl}${this.endpoint}/${id}`);
  }

  create(data: TCreate): Observable<T> {
    return this.http.post<T>(`${this.baseUrl}${this.endpoint}`, data);
  }

  update(id: string, data: TUpdate): Observable<T> {
    return this.http.put<T>(`${this.baseUrl}${this.endpoint}/${id}`, data);
  }

  delete(id: string): Observable<void> {
    return this.http.delete<void>(`${this.baseUrl}${this.endpoint}/${id}`);
  }

  getAllList(filters?: Record<string, any>): Observable<T[]> {
    return this.getAll(filters).pipe(map((r) => r.items ?? []));
  }
}
