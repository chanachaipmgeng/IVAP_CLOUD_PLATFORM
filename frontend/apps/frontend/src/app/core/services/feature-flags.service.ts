import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, shareReplay } from 'rxjs';
import { environment } from '../../../environments/environment';

/**
 * Runtime feature flags from ``GET /auth/feature-flags`` (same map as superadmin UI).
 * Cache clears on logout so the next session refetches.
 */
@Injectable({ providedIn: 'root' })
export class FeatureFlagsService {
  private http = inject(HttpClient);
  private baseUrl = `${environment.apiUrl}/auth`;
  private cache$?: Observable<Record<string, boolean>>;

  getFlags(): Observable<Record<string, boolean>> {
    if (!this.cache$) {
      this.cache$ = this.http
        .get<Record<string, boolean>>(`${this.baseUrl}/feature-flags`)
        .pipe(shareReplay(1));
    }
    return this.cache$;
  }

  clear(): void {
    this.cache$ = undefined;
  }
}
