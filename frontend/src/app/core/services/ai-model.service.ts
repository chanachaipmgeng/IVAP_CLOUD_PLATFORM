import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import { AIModelCreate, AIModelResponse, AIModelUpdate } from '../models';

@Injectable({ providedIn: 'root' })
export class AIModelService {
  private http = inject(HttpClient);
  private baseUrl = `${environment.apiUrl}/superadmin/models`;

  list(params: { skip?: number; limit?: number } = {}): Observable<AIModelResponse[]> {
    let httpParams = new HttpParams();
    if (params.skip != null) httpParams = httpParams.set('skip', params.skip);
    if (params.limit != null) httpParams = httpParams.set('limit', params.limit);
    return this.http.get<AIModelResponse[]>(this.baseUrl, { params: httpParams });
  }

  create(data: AIModelCreate): Observable<AIModelResponse> {
    return this.http.post<AIModelResponse>(this.baseUrl, data);
  }

  update(id: string, data: AIModelUpdate): Observable<AIModelResponse> {
    return this.http.put<AIModelResponse>(`${this.baseUrl}/${id}`, data);
  }
}
