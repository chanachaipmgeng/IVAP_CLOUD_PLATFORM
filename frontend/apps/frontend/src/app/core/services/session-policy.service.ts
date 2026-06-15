import { Injectable, computed, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, of, tap } from 'rxjs';
import { catchError } from 'rxjs/operators';
import { environment } from '../../../environments/environment';
import { SessionPolicyResponse } from '../models';
import { SystemFeaturesService } from './system-features.service';

const DEFAULT_POLICY: SessionPolicyResponse = {
  idle_timeout_minutes: 15,
  idle_warning_lead_minutes: 1,
  access_token_expire_minutes: 30,
  refresh_token_enabled: true,
};

@Injectable({ providedIn: 'root' })
export class SessionPolicyService {
  private http = inject(HttpClient);
  private systemFeatures = inject(SystemFeaturesService);

  private readonly _policy = signal<SessionPolicyResponse>({ ...DEFAULT_POLICY });
  private readonly _loaded = signal(false);

  readonly policy = computed(() => this._policy());
  readonly idleTimeoutMinutes = computed(() => this._policy().idle_timeout_minutes);
  readonly idleWarningMinutes = computed(() => {
    const p = this._policy();
    return Math.max(1, p.idle_timeout_minutes - p.idle_warning_lead_minutes);
  });
  readonly accessTokenExpireMinutes = computed(() => this._policy().access_token_expire_minutes);
  readonly refreshEnabled = computed(() => this._policy().refresh_token_enabled);

  applyPlatformDefaults(): void {
    this.systemFeatures.ensureLoaded();
    const feat = this.systemFeatures.features();
    this._policy.set({
      idle_timeout_minutes: feat.default_session_idle_timeout_minutes ?? 15,
      idle_warning_lead_minutes: feat.default_session_idle_warning_lead_minutes ?? 1,
      access_token_expire_minutes: feat.access_token_expire_minutes ?? 30,
      refresh_token_enabled: feat.refresh_token_enabled ?? true,
    });
  }

  refresh(): Observable<SessionPolicyResponse> {
    return this.http
      .get<SessionPolicyResponse>(`${environment.apiUrl}/auth/session-policy`)
      .pipe(
        tap((next) => {
          if (next && typeof next === 'object') {
            this._policy.set({ ...DEFAULT_POLICY, ...next });
            this._loaded.set(true);
          }
        }),
        catchError(() => {
          this.applyPlatformDefaults();
          return of(this._policy());
        }),
      );
  }

  ensureLoaded(): void {
    if (this._loaded()) return;
    this.refresh().subscribe();
  }

  clear(): void {
    this._loaded.set(false);
    this.applyPlatformDefaults();
  }
}
