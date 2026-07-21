import { Component, OnDestroy, OnInit, inject } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';

@Component({
  selector: 'app-not-found',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [RouterLink, MatButtonModule, MatIconModule, TranslateModule],
  template: `
    <div
      class="min-h-screen flex flex-col items-center justify-center text-center px-4 relative overflow-hidden"
      style="background: var(--bg-primary);"
    >
      <!-- Decorative background elements -->
      <div class="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] rounded-full opacity-10 pointer-events-none" style="background: radial-gradient(circle, var(--accent-cyan) 0%, transparent 70%); filter: blur(40px);"></div>

      <p
        class="text-9xl font-bold font-mono mb-4 tracking-tighter"
        style="color: rgba(6, 182, 212, 0.15); text-shadow: 0 0 40px rgba(6, 182, 212, 0.4);"
      >404</p>
      <h1 class="page-title mb-3">
        {{ 'ERROR.NOT_FOUND_TITLE' | translate: { default: 'Page Not Found' } }}
      </h1>
      <p class="text-muted mb-8 max-w-md text-lg">
        {{ 'ERROR.NOT_FOUND_MESSAGE' | translate: { default: "The page you are looking for doesn't exist or has been moved." } }}
      </p>
      
      <div class="flex flex-col sm:flex-row gap-4 mb-12">
        <a mat-flat-button color="primary" class="!px-8 !py-6 !text-base" routerLink="/app/dashboard">
          <mat-icon>dashboard</mat-icon>
          {{ 'ERROR.GO_HOME' | translate: { default: 'Go to Dashboard' } }}
        </a>
        <button type="button" mat-stroked-button class="!px-8 !py-6 !text-base" (click)="goBack()">
          <mat-icon>arrow_back</mat-icon>
          {{ 'ERROR.GO_BACK' | translate: { default: 'Go Back' } }}
        </button>
      </div>

      <div class="text-xs text-muted flex items-center gap-2">
        <mat-icon class="!text-[14px] !w-[14px] !h-[14px] animate-spin">hourglass_empty</mat-icon>
        <span>Redirecting to dashboard in {{ countdown }} seconds...</span>
      </div>
    </div>
  `,
})
export class NotFoundComponent implements OnInit, OnDestroy {
  private router = inject(Router);
  countdown = 10;
  private intervalId: ReturnType<typeof setInterval> | undefined;

  ngOnInit() {
    this.intervalId = setInterval(() => {
      this.countdown--;
      if (this.countdown <= 0) {
        this.goHome();
      }
    }, 1000);
  }

  ngOnDestroy() {
    if (this.intervalId) {
      clearInterval(this.intervalId);
    }
  }

  goHome() {
    void this.router.navigate(['/app/dashboard']);
  }

  goBack() {
    window.history.back();
  }
}
