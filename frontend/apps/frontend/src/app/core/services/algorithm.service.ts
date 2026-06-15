import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import { AlgorithmCategory, AlgorithmDefinition } from '../models';

@Injectable({ providedIn: 'root' })
export class AlgorithmService {
  private http = inject(HttpClient);
  private baseUrl = `${environment.apiUrl}/algorithms`;

  list(params: { category?: string; search?: string; is_active?: boolean } = {}): Observable<AlgorithmDefinition[]> {
    let httpParams = new HttpParams();
    if (params.category) httpParams = httpParams.set('category', params.category);
    if (params.search) httpParams = httpParams.set('search', params.search);
    if (params.is_active != null) httpParams = httpParams.set('is_active', params.is_active);
    return this.http.get<AlgorithmDefinition[]>(this.baseUrl, { params: httpParams });
  }

  getByCode(code: string): Observable<AlgorithmDefinition> {
    return this.http.get<AlgorithmDefinition>(`${this.baseUrl}/${code}`);
  }

  getCategories(): Observable<AlgorithmCategory[]> {
    return this.http.get<AlgorithmCategory[]>(`${this.baseUrl}/categories`);
  }
}
