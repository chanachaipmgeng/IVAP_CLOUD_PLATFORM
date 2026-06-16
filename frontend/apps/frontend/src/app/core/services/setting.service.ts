import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  AIDefaultConfigUpdate,
  CompanySettingResponse,
  NotificationSettingsUpdate,
  RetentionPolicyUpdate,
  SessionPolicyUpdate,
  TestNotificationRequest,
  TestNotificationResponse,
} from '../models';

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

  updateSessionPolicy(data: SessionPolicyUpdate): Observable<CompanySettingResponse> {
    return this.http.put<CompanySettingResponse>(`${this.baseUrl}/session-policy`, data);
  }

  updateRetention(data: RetentionPolicyUpdate): Observable<CompanySettingResponse> {
    return this.http.put<CompanySettingResponse>(`${this.baseUrl}/retention`, data);
  }

  testNotification(body: TestNotificationRequest): Observable<TestNotificationResponse> {
    return this.http.post<TestNotificationResponse>(`${this.baseUrl}/test-notification`, body);
  }
}
