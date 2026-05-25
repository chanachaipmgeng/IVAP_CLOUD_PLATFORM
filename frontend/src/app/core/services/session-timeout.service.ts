import { Injectable, inject, NgZone, OnDestroy } from '@angular/core';
import { MatDialog } from '@angular/material/dialog';
import { Router } from '@angular/router';
import { fromEvent, merge, Subscription, timer } from 'rxjs';
import { throttleTime } from 'rxjs/operators';
import { TranslateService } from '@ngx-translate/core';
import { AuthService } from './auth.service';
import { ConfirmDialogComponent } from '../../shared/components/confirm-dialog/confirm-dialog.component';
import { APP_DIALOG_DEFAULTS } from '../dialog/app-dialog-defaults';

@Injectable({ providedIn: 'root' })
export class SessionTimeoutService implements OnDestroy {
  private authService = inject(AuthService);
  private dialog = inject(MatDialog);
  private translate = inject(TranslateService);
  private ngZone = inject(NgZone);
  private router = inject(Router);

  private readonly TIMEOUT_MINUTES = 15;
  private readonly WARNING_MINUTES = 14;

  private activitySubscription?: Subscription;
  private timerSubscription?: Subscription;
  private warningDialogRef: any = null;

  private lastActivity = Date.now();

  startTracking(): void {
    if (this.activitySubscription) return; // Already tracking

    this.lastActivity = Date.now();

    this.ngZone.runOutsideAngular(() => {
      this.activitySubscription = merge(
        fromEvent(document, 'mousemove'),
        fromEvent(document, 'keydown'),
        fromEvent(document, 'click'),
        fromEvent(document, 'scroll')
      )
        .pipe(throttleTime(1000)) // Throttle to max 1 event per second
        .subscribe(() => {
          this.lastActivity = Date.now();
          if (this.warningDialogRef) {
            this.ngZone.run(() => {
              this.warningDialogRef.close(true);
              this.warningDialogRef = null;
            });
          }
        });

      // Check every 30 seconds
      this.timerSubscription = timer(0, 30000).subscribe(() => {
        this.checkInactivity();
      });
    });
  }

  stopTracking(): void {
    if (this.activitySubscription) {
      this.activitySubscription.unsubscribe();
      this.activitySubscription = undefined;
    }
    if (this.timerSubscription) {
      this.timerSubscription.unsubscribe();
      this.timerSubscription = undefined;
    }
    if (this.warningDialogRef) {
      this.warningDialogRef.close();
      this.warningDialogRef = null;
    }
  }

  private checkInactivity(): void {
    // Only enforce if the user is authenticated (e.g. we have a token or we are not on login page)
    const currentPath = this.router.url;
    if (currentPath.includes('/login') || currentPath.includes('/register') || currentPath.includes('/forgot-password')) {
        return;
    }

    const now = Date.now();
    const elapsedMinutes = (now - this.lastActivity) / 60000;

    if (elapsedMinutes >= this.TIMEOUT_MINUTES) {
      this.ngZone.run(() => {
        this.stopTracking();
        this.authService.logout();
        // Option to show a toast that session expired
      });
    } else if (elapsedMinutes >= this.WARNING_MINUTES && !this.warningDialogRef) {
      this.ngZone.run(() => {
        this.showWarningDialog();
      });
    }
  }

  private showWarningDialog(): void {
    this.warningDialogRef = this.dialog.open(ConfirmDialogComponent, {
      ...APP_DIALOG_DEFAULTS,
      disableClose: true,
      data: {
        title: 'Session Expiring',
        message: `Your session will expire in less than 1 minute due to inactivity. Do you want to stay logged in?`,
        confirmText: 'Stay Logged In',
        cancelText: 'Logout',
        color: 'primary',
        icon: 'timer'
      }
    });

    this.warningDialogRef.afterClosed().subscribe((result: boolean) => {
      this.warningDialogRef = null;
      if (result) {
        // User wants to stay logged in
        this.lastActivity = Date.now();
      } else if (result === false) {
        // User clicked Logout
        this.stopTracking();
        this.authService.logout();
      }
    });
  }

  ngOnDestroy(): void {
    this.stopTracking();
  }
}
