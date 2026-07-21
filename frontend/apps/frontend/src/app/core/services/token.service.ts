import { Injectable } from '@angular/core';
import { TokenPayload } from '../models';

const TOKEN_KEY = 'access_token';
const REFRESH_TOKEN_KEY = 'refresh_token';

@Injectable({ providedIn: 'root' })
export class TokenService {
  /** Cached decoded JWT payload — invalidated on save/remove */
  private cachedPayload: TokenPayload | null | undefined = undefined;

  saveToken(accessToken: string, remember = true, refreshToken?: string | null): void {
    this.cachedPayload = undefined;
    const storage = remember ? localStorage : sessionStorage;
    storage.setItem(TOKEN_KEY, accessToken);
    if (refreshToken) {
      storage.setItem(REFRESH_TOKEN_KEY, refreshToken);
    } else {
      storage.removeItem(REFRESH_TOKEN_KEY);
      (remember ? sessionStorage : localStorage).removeItem(REFRESH_TOKEN_KEY);
    }
    if (remember) {
      sessionStorage.removeItem(TOKEN_KEY);
      sessionStorage.removeItem(REFRESH_TOKEN_KEY);
    } else {
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(REFRESH_TOKEN_KEY);
    }
  }

  getToken(): string | null {
    return localStorage.getItem(TOKEN_KEY) ?? sessionStorage.getItem(TOKEN_KEY);
  }

  getRefreshToken(): string | null {
    return (
      localStorage.getItem(REFRESH_TOKEN_KEY) ?? sessionStorage.getItem(REFRESH_TOKEN_KEY)
    );
  }

  removeToken(): void {
    this.cachedPayload = undefined;
    localStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(REFRESH_TOKEN_KEY);
    sessionStorage.removeItem(REFRESH_TOKEN_KEY);
  }

  decodeToken(): TokenPayload | null {
    if (this.cachedPayload !== undefined) {
      return this.cachedPayload as TokenPayload | null;
    }
    const token = this.getToken();
    if (!token) {
      this.cachedPayload = null;
      return null;
    }

    try {
      const payload = token.split('.')[1];
      const decoded = atob(payload.replace(/-/g, '+').replace(/_/g, '/'));
      const parsed: TokenPayload = JSON.parse(decoded);
      this.cachedPayload = parsed;
      return parsed;
    } catch {
      this.cachedPayload = null;
      return null;
    }
  }

  expiresAtMs(): number | null {
    const payload = this.decodeToken();
    if (!payload?.exp) return null;
    return payload.exp * 1000;
  }

  isExpired(): boolean {
    const payload = this.decodeToken();
    if (!payload) return true;
    return Date.now() >= payload.exp * 1000;
  }

  expiresWithinMs(withinMs: number): boolean {
    const exp = this.expiresAtMs();
    if (exp == null) return true;
    return exp - Date.now() <= withinMs;
  }

  getRole(): string | null {
    return this.decodeToken()?.role ?? null;
  }

  getAssignedRoleCode(): string | null {
    return this.decodeToken()?.assigned_role_code ?? null;
  }

  getPermissions(): string[] {
    return this.decodeToken()?.permissions ?? [];
  }

  /** True while this token only opens the MFA-enrollment endpoints. */
  isMfaEnrollmentPending(): boolean {
    return this.decodeToken()?.mfa_pending === true;
  }

  getCompanyId(): string | null {
    return this.decodeToken()?.company_id ?? null;
  }

  isAuthenticated(): boolean {
    return !!this.getToken() && !this.isExpired();
  }
}
