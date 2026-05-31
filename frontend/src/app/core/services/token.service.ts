import { Injectable } from '@angular/core';
import { TokenPayload } from '../models';

const TOKEN_KEY = 'access_token';

@Injectable({ providedIn: 'root' })
export class TokenService {
  /** Cached decoded JWT payload — invalidated on save/remove */
  private cachedPayload: TokenPayload | null | undefined = undefined;

  saveToken(token: string, remember = true): void {
    this.cachedPayload = undefined; // invalidate cache
    if (remember) {
      localStorage.setItem(TOKEN_KEY, token);
    } else {
      sessionStorage.setItem(TOKEN_KEY, token);
    }
  }

  getToken(): string | null {
    return localStorage.getItem(TOKEN_KEY) ?? sessionStorage.getItem(TOKEN_KEY);
  }

  removeToken(): void {
    this.cachedPayload = undefined; // invalidate cache
    localStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(TOKEN_KEY);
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

  isExpired(): boolean {
    const payload = this.decodeToken();
    if (!payload) return true;
    return Date.now() >= payload.exp * 1000;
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

  getCompanyId(): string | null {
    return this.decodeToken()?.company_id ?? null;
  }

  isAuthenticated(): boolean {
    return !!this.getToken() && !this.isExpired();
  }
}

