import { Injectable, computed, inject, signal } from '@angular/core';
import { Observable, of } from 'rxjs';
import { catchError, map, tap } from 'rxjs/operators';

import { RbacMeResponse } from '../models/enterprise.model';
import { EnterpriseService } from './enterprise.service';
import { SystemFeaturesService } from './system-features.service';
import { TokenService } from './token.service';

function permissionGranted(have: readonly string[], need: string): boolean {
  if (have.includes('*')) return true;
  if (have.includes(need)) return true;
  return have.some((p) => p.endsWith(':*') && need.startsWith(p.slice(0, -1)));
}

/** Legacy role → permissions when RBAC snapshot is not loaded yet. */
const LEGACY_ROLE_PERMISSIONS: Record<string, readonly string[]> = {
  superadmin: ['*'],
  company_admin: [
    'cameras:read',
    'cameras:write',
    'pipelines:read',
    'pipelines:write',
    'events:read',
    'events:write',
    'users:read',
    'users:write',
    'settings:read',
    'settings:write',
    'models:read',
    'models:write',
    'ai_studio:read',
    'ai_studio:write',
  ],
  user: [
    'cameras:read',
    'pipelines:read',
    'events:read',
    'settings:read',
    'ai_studio:read',
  ],
};

@Injectable({ providedIn: 'root' })
export class RbacService {
  private enterprise = inject(EnterpriseService);
  private features = inject(SystemFeaturesService);
  private token = inject(TokenService);

  private readonly _me = signal<RbacMeResponse | null>(null);
  private readonly _loaded = signal(false);

  readonly me = computed(() => this._me());
  readonly permissions = computed(() => this._me()?.permissions ?? []);
  readonly roles = computed(() => this._me()?.roles ?? []);

  /** Load (or refresh) effective permissions from the API. */
  refresh(): Observable<RbacMeResponse | null> {
    if (!this.token.getToken()) {
      this.clear();
      return of(null);
    }
    return this.enterprise.getRbacMe().pipe(
      tap((payload) => {
        this._me.set(payload);
        this._loaded.set(true);
      }),
      catchError(() => {
        this._loaded.set(true);
        return of(null);
      }),
    );
  }

  /** Wait until RBAC snapshot is loaded (or skipped when flag off). */
  ensureLoaded(): Observable<boolean> {
    if (this._loaded()) {
      return of(true);
    }
    if (!this.features.features().rbac_auth) {
      this._loaded.set(true);
      return of(true);
    }
    return this.refresh().pipe(map(() => true));
  }

  clear(): void {
    this._me.set(null);
    this._loaded.set(false);
  }

  hasPermission(permission: string): boolean {
    const fromApi = this._me()?.permissions;
    if (fromApi?.length) {
      return permissionGranted(fromApi, permission);
    }
    const fromJwt = this.token.getPermissions();
    if (fromJwt.length) {
      return permissionGranted(fromJwt, permission);
    }
    const role = this.token.getRole() ?? '';
    const legacy = LEGACY_ROLE_PERMISSIONS[role] ?? [];
    return permissionGranted(legacy, permission);
  }

  hasAnyPermission(...permissions: string[]): boolean {
    return permissions.some((p) => this.hasPermission(p));
  }

  hasRole(...roles: string[]): boolean {
    const fromApi = this._me()?.roles;
    if (fromApi?.length) {
      return roles.some((r) => fromApi.includes(r));
    }
    const role = this.token.getRole() ?? '';
    return roles.includes(role);
  }
}
