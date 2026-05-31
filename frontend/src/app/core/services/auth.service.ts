import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, tap } from 'rxjs';
import { Router } from '@angular/router';
import { environment } from '../../../environments/environment';
import {
  AccessRequest,
  AuthPublicMessage,
  ForgotPasswordRequest,
  SsoDiscoverOption,
  Token,
  UserCreate,
  UserLogin,
  UserResponse,
} from '../models';
import { TokenService } from './token.service';
import { FeatureFlagsService } from './feature-flags.service';
import { RbacService } from './rbac.service';
import { WebSocketService } from './websocket.service';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private http = inject(HttpClient);
  private tokenService = inject(TokenService);
  private featureFlags = inject(FeatureFlagsService);
  private rbac = inject(RbacService);
  private wsService = inject(WebSocketService);
  private router = inject(Router);
  private baseUrl = `${environment.apiUrl}/auth`;

  login(data: UserLogin, remember = true): Observable<Token> {
    return this.http.post<Token>(`${this.baseUrl}/login`, data).pipe(
      tap((res) => this.tokenService.saveToken(res.access_token, remember))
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

  changePassword(data: any): Observable<UserResponse> {
    return this.http.post<UserResponse>(`${this.baseUrl}/change-password`, data);
  }

  getMe(): Observable<UserResponse> {
    return this.http.get<UserResponse>(`${this.baseUrl}/me`);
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

  completeSsoLogin(token: string, remember = true): void {
    this.tokenService.saveToken(token, remember);
  }

  logout(): void {
    this.wsService.resetSharedEventsConnection();
    this.featureFlags.clear();
    this.rbac.clear();
    this.tokenService.removeToken();
    this.router.navigate(['/']);
  }
}
