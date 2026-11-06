import { Component } from '@angular/core';
import { RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';

@Component({
  selector: 'app-server-error',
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
      <div class="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] rounded-full opacity-10 pointer-events-none" style="background: radial-gradient(circle, var(--accent-red) 0%, transparent 70%); filter: blur(40px);"></div>
      
      <p
        class="text-9xl font-bold font-mono mb-4 tracking-tighter"
        style="color: rgba(239, 68, 68, 0.15); text-shadow: 0 0 40px rgba(239, 68, 68, 0.4);"
      >500</p>
      
      <div class="icon-tile icon-tile--2xl w-16 h-16 rounded-full mb-6 animate-pulse" style="background: rgba(239, 68, 68, 0.1);">
        <mat-icon class="text-red-500">dns</mat-icon>
      </div>

      <h1 class="page-title mb-3">
        {{ 'ERROR.SERVER_TITLE' | translate: { default: 'Internal Server Error' } }}
      </h1>
      <p class="text-muted mb-8 max-w-md text-lg">
        {{ 'ERROR.SERVER_MESSAGE' | translate: { default: 'Oops, something went wrong on our servers. We are currently looking into the issue.' } }}
      </p>
      
      <div class="flex flex-col sm:flex-row gap-4 mb-12">
        <button type="button" mat-flat-button color="primary" class="!px-8 !py-6 !text-base" (click)="reload()">
          <mat-icon>refresh</mat-icon>
          {{ 'ERROR.RETRY' | translate: { default: 'Try Again' } }}
        </button>
        <a mat-stroked-button class="!px-8 !py-6 !text-base" routerLink="/app/dashboard">
          <mat-icon>dashboard</mat-icon>
          {{ 'ERROR.GO_HOME' | translate: { default: 'Go to Dashboard' } }}
        </a>
      </div>
    </div>
  `,
})
export class ServerErrorComponent {
  reload() {
    window.location.reload();
  }
}
