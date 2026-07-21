import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  AIDefaultConfigUpdate,
  CompanySettingResponse,
  NotificationSettingsUpdate,
  RetentionPolicyUpdate,
  SecurityPolicy,
  SessionPolicyUpdate,
  SoundRegistryResponse,
  SoundRegistryUpdate,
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

  getSecurityPolicy(): Observable<SecurityPolicy> {
    return this.http.get<SecurityPolicy>(`${this.baseUrl}/security-policy`);
  }

  /** Roles this tenant requires TOTP from — added on top of the platform floor. */
  updateSecurityPolicy(mfaRequiredRoles: string[]): Observable<SecurityPolicy> {
    return this.http.put<SecurityPolicy>(`${this.baseUrl}/security-policy`, {
      mfa_required_roles: mfaRequiredRoles,
    });
  }

  testNotification(body: TestNotificationRequest): Observable<TestNotificationResponse> {
    return this.http.post<TestNotificationResponse>(`${this.baseUrl}/test-notification`, body);
  }

  /** Tenant event-sound registry — readable by any authenticated tenant user. */
  getSoundRegistry(): Observable<SoundRegistryResponse> {
    return this.http.get<SoundRegistryResponse>(`${this.baseUrl}/sound-registry`);
  }

  /** Update the tenant event-sound registry (requires settings:write). */
  updateSoundRegistry(data: SoundRegistryUpdate): Observable<SoundRegistryResponse> {
    return this.http.put<SoundRegistryResponse>(`${this.baseUrl}/sound-registry`, data);
  }

  /** Upload a custom sound file (multipart; requires settings:write). */
  uploadCustomSound(file: File, label?: string): Observable<SoundRegistryResponse> {
    const form = new FormData();
    form.append('file', file);
    if (label) form.append('label', label);
    return this.http.post<SoundRegistryResponse>(`${this.baseUrl}/sound-registry/sounds`, form);
  }

  /** Delete a tenant custom sound (requires settings:write). */
  deleteCustomSound(soundId: string): Observable<SoundRegistryResponse> {
    return this.http.delete<SoundRegistryResponse>(
      `${this.baseUrl}/sound-registry/sounds/${encodeURIComponent(soundId)}`,
    );
  }
}
