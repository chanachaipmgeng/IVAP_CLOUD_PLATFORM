import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import { AIDefaultConfigUpdate, CompanySettingResponse, NotificationSettingsUpdate } from '../models';

@Injectable({ providedIn: 'root' })
export class SettingService {
  private http = inject(HttpClient);
  private baseUrl = `${environment.apiUrl}/settings`;

  get(): Observable<CompanySettingResponse> {
    return this.http.get<CompanySettingResponse>(this.baseUrl);
  }

  updateNotifications(data: NotificationSettingsUpdate): Observable<CompanySettingResponse> {
    return this.http.put<CompanySettingResponse>(`${this.baseUrl}/notifications`, data);
  }

  updateAIConfig(data: AIDefaultConfigUpdate): Observable<CompanySettingResponse> {
    return this.http.put<CompanySettingResponse>(`${this.baseUrl}/ai-config`, data);
  }
}
