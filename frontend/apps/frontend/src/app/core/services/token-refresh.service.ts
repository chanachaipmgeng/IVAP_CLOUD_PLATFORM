import { Injectable, Injector, inject, OnDestroy } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Subscription, timer } from 'rxjs';
import { catchError } from 'rxjs/operators';
import { of } from 'rxjs';
import { environment } from '../../../environments/environment';
import { Token } from '../models';
import { AuthService } from './auth.service';
import { SessionPolicyService } from './session-policy.service';
import { TokenService } from './token.service';

/** Silently refresh JWT access tokens before expiry when refresh tokens are enabled. */
@Injectable({ providedIn: 'root' })
export class TokenRefreshService implements OnDestroy {
  private http = inject(HttpClient);
  private tokenService = inject(TokenService);
  private injector = inject(Injector);
  private sessionPolicy = inject(SessionPolicyService);

  private timerSub?: Subscription;
  private refreshing = false;

  start(): void {
    if (this.timerSub) return;
    this.timerSub = timer(15_000, 60_000).subscribe(() => this.tick());
  }

  stop(): void {
    this.timerSub?.unsubscribe();
    this.timerSub = undefined;
  }

  private tick(): void {
    if (!this.tokenService.getToken()) return;
    if (!this.sessionPolicy.refreshEnabled()) return;

    const refresh = this.tokenService.getRefreshToken();
    if (!refresh) return;

    const leadMs = Math.max(120_000, 3 * 60_000);
    if (!this.tokenService.expiresWithinMs(leadMs)) return;
    if (this.refreshing) return;

    this.refreshing = true;
    this.http
      .post<Token>(`${environment.apiUrl}/auth/refresh`, { refresh_token: refresh })
      .pipe(
        catchError(() => {
          this.injector.get(AuthService).logout('/login?reason=session_expired');
          return of(null);
        }),
      )
      .subscribe({
        next: (res) => {
          this.refreshing = false;
          if (!res?.access_token) return;
          const remember = !!localStorage.getItem('access_token');
          this.tokenService.saveToken(res.access_token, remember, res.refresh_token ?? refresh);
          this.sessionPolicy.refresh().subscribe();
        },
        error: () => {
          this.refreshing = false;
        },
      });
  }

  ngOnDestroy(): void {
    this.stop();
  }
}
