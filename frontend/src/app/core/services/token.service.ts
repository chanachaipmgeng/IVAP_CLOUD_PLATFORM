import { Injectable } from '@angular/core';
import { TokenPayload } from '../models';

const TOKEN_KEY = 'access_token';

@Injectable({ providedIn: 'root' })
export class TokenService {
  saveToken(token: string, remember = true): void {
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
    localStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(TOKEN_KEY);
  }

  decodeToken(): TokenPayload | null {
    const token = this.getToken();
    if (!token) return null;

    try {
      const payload = token.split('.')[1];
      const decoded = atob(payload.replace(/-/g, '+').replace(/_/g, '/'));
      return JSON.parse(decoded);
    } catch {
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

  getCompanyId(): string | null {
    return this.decodeToken()?.company_id ?? null;
  }

  isAuthenticated(): boolean {
    return !!this.getToken() && !this.isExpired();
  }
}
