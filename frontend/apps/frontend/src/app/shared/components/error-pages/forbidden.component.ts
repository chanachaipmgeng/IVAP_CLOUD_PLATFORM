import { Component, inject } from '@angular/core';
import { Location } from '@angular/common';
import { RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';

@Component({
  selector: 'app-forbidden',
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
      <div class="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] rounded-full opacity-10 pointer-events-none" style="background: radial-gradient(circle, var(--accent-orange) 0%, transparent 70%); filter: blur(40px);"></div>
      
      <p
        class="text-9xl font-bold font-mono mb-4 tracking-tighter"
        style="color: rgba(245, 158, 11, 0.15); text-shadow: 0 0 40px rgba(245, 158, 11, 0.4);"
      >403</p>
      
      <div class="icon-tile icon-tile--2xl w-16 h-16 rounded-full mb-6" style="background: rgba(245, 158, 11, 0.1);">
        <mat-icon class="text-orange-500">lock</mat-icon>
      </div>

      <h1 class="page-title mb-3">
        {{ 'ERROR.FORBIDDEN_TITLE' | translate: { default: 'Access Denied' } }}
      </h1>
      <p class="text-muted mb-8 max-w-md text-lg">
        {{ 'ERROR.FORBIDDEN_MESSAGE' | translate: { default: 'You do not have permission to view this page. Please contact your administrator if you believe this is a mistake.' } }}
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
    </div>
  `,
})
export class ForbiddenComponent {
  private location = inject(Location);

  goBack() {
    this.location.back();
  }
}
