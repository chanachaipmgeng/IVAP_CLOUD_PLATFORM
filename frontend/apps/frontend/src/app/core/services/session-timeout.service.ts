import { Injectable, inject, NgZone, OnDestroy } from '@angular/core';
import { MatDialog } from '@angular/material/dialog';
import { Router } from '@angular/router';
import { fromEvent, merge, Subscription, timer } from 'rxjs';
import { throttleTime } from 'rxjs/operators';
import { TranslateService } from '@ngx-translate/core';
import { AuthService } from './auth.service';
import { SessionPolicyService } from './session-policy.service';
import { TokenService } from './token.service';
import { ConfirmDialogComponent } from '../../shared/components/confirm-dialog/confirm-dialog.component';
import { APP_M3_DIALOG_DEFAULTS } from '../dialog/app-dialog-defaults';

@Injectable({ providedIn: 'root' })
export class SessionTimeoutService implements OnDestroy {
  private authService = inject(AuthService);
  private sessionPolicy = inject(SessionPolicyService);
  private tokenService = inject(TokenService);
  private dialog = inject(MatDialog);
  private translate = inject(TranslateService);
  private ngZone = inject(NgZone);
  private router = inject(Router);

  private activitySubscription?: Subscription;
  private timerSubscription?: Subscription;
  private policySubscription?: Subscription;
  private warningDialogRef: ReturnType<MatDialog['open']> | null = null;

  private lastActivity = Date.now();

  startTracking(): void {
    if (this.activitySubscription) return;

    this.lastActivity = Date.now();
    this.sessionPolicy.applyPlatformDefaults();
    if (this.tokenService.isAuthenticated()) {
      this.policySubscription = this.sessionPolicy.refresh().subscribe();
    }

    this.ngZone.runOutsideAngular(() => {
      this.activitySubscription = merge(
        fromEvent(document, 'mousemove'),
        fromEvent(document, 'keydown'),
        fromEvent(document, 'click'),
        fromEvent(document, 'scroll'),
      )
        .pipe(throttleTime(1000))
        .subscribe(() => {
          this.lastActivity = Date.now();
          if (this.warningDialogRef) {
            this.ngZone.run(() => {
              this.warningDialogRef?.close(true);
              this.warningDialogRef = null;
            });
          }
        });

      this.timerSubscription = timer(0, 30000).subscribe(() => {
        this.checkInactivity();
      });
    });
  }

  stopTracking(): void {
    this.activitySubscription?.unsubscribe();
    this.activitySubscription = undefined;
    this.timerSubscription?.unsubscribe();
    this.timerSubscription = undefined;
    this.policySubscription?.unsubscribe();
    this.policySubscription = undefined;
    if (this.warningDialogRef) {
      this.warningDialogRef.close();
      this.warningDialogRef = null;
    }
  }

  private checkInactivity(): void {
    const currentPath = this.router.url;
    if (
      currentPath.includes('/login') ||
      currentPath.includes('/register') ||
      currentPath.includes('/forgot-password')
    ) {
      return;
    }

    const policy = this.sessionPolicy.policy();
    const timeoutMinutes = policy.idle_timeout_minutes;
    const warningMinutes = Math.max(
      0,
      timeoutMinutes - policy.idle_warning_lead_minutes,
    );

    const elapsedMinutes = (Date.now() - this.lastActivity) / 60000;

    if (elapsedMinutes >= timeoutMinutes) {
      this.ngZone.run(() => {
        this.stopTracking();
        this.authService.logout('/login?reason=idle_timeout');
      });
    } else if (elapsedMinutes >= warningMinutes && !this.warningDialogRef) {
      this.ngZone.run(() => {
        this.showWarningDialog(policy.idle_warning_lead_minutes);
      });
    }
  }

  private showWarningDialog(leadMinutes: number): void {
    this.warningDialogRef = this.dialog.open(ConfirmDialogComponent, {
      ...APP_M3_DIALOG_DEFAULTS,
      disableClose: true,
      data: {
        title: this.translate.instant('SESSION_TIMEOUT.WARNING_TITLE'),
        message: this.translate.instant('SESSION_TIMEOUT.WARNING_MESSAGE', {
          minutes: leadMinutes,
        }),
        confirmText: this.translate.instant('SESSION_TIMEOUT.STAY_LOGGED_IN'),
        cancelText: this.translate.instant('SESSION_TIMEOUT.LOGOUT_NOW'),
        color: 'primary',
        icon: 'timer',
      },
    });

    this.warningDialogRef.afterClosed().subscribe((result: unknown) => {
      this.warningDialogRef = null;
      if (result === true) {
        this.lastActivity = Date.now();
      } else if (result === false) {
        this.stopTracking();
        this.authService.logout('/login?reason=idle_timeout');
      }
    });
  }

  ngOnDestroy(): void {
    this.stopTracking();
  }
}
