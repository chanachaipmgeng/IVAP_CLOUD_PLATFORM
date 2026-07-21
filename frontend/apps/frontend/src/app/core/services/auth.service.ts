import { Injectable, Injector, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, of, tap } from 'rxjs';
import { catchError } from 'rxjs/operators';
import { Router } from '@angular/router';
import { environment } from '../../../environments/environment';
import {
  AccessRequest,
  AuthPublicMessage,
  ForgotPasswordRequest,
  MfaSetupResponse,
  SsoDiscoverOption,
  Token,
  UserCreate,
  UserLogin,
  UserResponse,
} from '../models';
import { TokenService } from './token.service';
import { FeatureFlagsService } from './feature-flags.service';
import { RbacService } from './rbac.service';
import { SystemFeaturesService } from './system-features.service';
import { WebSocketService } from './websocket.service';
import { SessionPolicyService } from './session-policy.service';
import { TokenRefreshService } from './token-refresh.service';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private http = inject(HttpClient);
  private tokenService = inject(TokenService);
  private featureFlags = inject(FeatureFlagsService);
  private rbac = inject(RbacService);
  private systemFeatures = inject(SystemFeaturesService);
  private wsService = inject(WebSocketService);
  private sessionPolicy = inject(SessionPolicyService);
  /** Lazy — breaks circular DI with ``TokenRefreshService``. */
  private injector = inject(Injector);
  private router = inject(Router);
  private baseUrl = `${environment.apiUrl}/auth`;

  login(data: UserLogin, remember = true): Observable<Token> {
    return this.http.post<Token>(`${this.baseUrl}/login`, data).pipe(
      tap((res) => {
        this.tokenService.saveToken(res.access_token, remember, res.refresh_token);
        // Re-fetch as the authenticated tenant so per-company feature_overrides
        // replace the anonymous snapshot loaded on the login page.
        this.systemFeatures.refresh().subscribe();
        this.sessionPolicy.refresh().subscribe();
        this.injector.get(TokenRefreshService).start();
      }),
    );
  }

  register(data: UserCreate): Observable<UserResponse> {
    return this.http.post<UserResponse>(`${this.baseUrl}/register`, data);
  }

  requestAccess(data: AccessRequest): Observable<AuthPublicMessage> {
    return this.http.post<AuthPublicMessage>(`${this.baseUrl}/access-request`, data);
  }

  forgotPassword(data: ForgotPasswordRequest): Observable<AuthPublicMessage> {
    return this.http.post<AuthPublicMessage>(`${this.baseUrl}/forgot-password`, data);
  }

  changePassword(data: { old_password: string; new_password: string }): Observable<UserResponse> {
    return this.http.post<UserResponse>(`${this.baseUrl}/change-password`, data);
  }

  getMe(): Observable<UserResponse> {
    return this.http.get<UserResponse>(`${this.baseUrl}/me`);
  }

  mfaSetup(): Observable<MfaSetupResponse> {
    return this.http.post<MfaSetupResponse>(`${this.baseUrl}/mfa/setup`, {});
  }

  mfaEnable(code: string): Observable<UserResponse> {
    return this.http.post<UserResponse>(`${this.baseUrl}/mfa/enable`, { code });
  }

  mfaDisable(code: string): Observable<UserResponse> {
    return this.http.post<UserResponse>(`${this.baseUrl}/mfa/disable`, { code });
  }

  discoverSsoProviders(email: string): Observable<SsoDiscoverOption[]> {
    return this.http.get<SsoDiscoverOption[]>(`${this.baseUrl}/sso/discover`, {
      params: { email },
    });
  }

  /** Full-page redirect to the API SSO start endpoint (302 → IdP). */
  startSsoLogin(providerId: string, email?: string): void {
    const base = `${this.baseUrl}/sso/${providerId}/start`;
    const q = email?.trim() ? `?email=${encodeURIComponent(email.trim())}` : '';
    globalThis.location.assign(`${base}${q}`);
  }

  completeSsoLogin(token: string, remember = true, refreshToken?: string | null): void {
    this.tokenService.saveToken(token, remember, refreshToken);
    this.systemFeatures.refresh().subscribe();
    this.sessionPolicy.refresh().subscribe();
    this.injector.get(TokenRefreshService).start();
  }

  refreshAccessToken(): Observable<Token> {
    const refresh = this.tokenService.getRefreshToken();
    if (!refresh) {
      return this.http.post<Token>(`${this.baseUrl}/refresh`, { refresh_token: '' });
    }
    return this.http.post<Token>(`${this.baseUrl}/refresh`, { refresh_token: refresh }).pipe(
      tap((res) => {
        const remember = !!localStorage.getItem('access_token');
        this.tokenService.saveToken(res.access_token, remember, res.refresh_token ?? refresh);
        this.sessionPolicy.refresh().subscribe();
      }),
    );
  }

  logout(redirectTo = '/login'): void {
    // Best-effort server-side revocation of both tokens (fire before local
    // cleanup so the interceptor still attaches the Authorization header).
    if (this.tokenService.getToken()) {
      this.http
        .post(`${this.baseUrl}/logout`, { refresh_token: this.tokenService.getRefreshToken() })
        .pipe(catchError(() => of(null)))
        .subscribe();
    }
    this.injector.get(TokenRefreshService).stop();
    this.wsService.resetSharedEventsConnection();
    this.featureFlags.clear();
    this.rbac.clear();
    this.systemFeatures.reset();
    this.sessionPolicy.clear();
    this.tokenService.removeToken();
    void this.router.navigateByUrl(redirectTo);
  }
}
