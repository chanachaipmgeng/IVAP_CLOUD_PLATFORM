import { Component } from '@angular/core';
import { RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';

@Component({
  selector: 'app-forbidden',
  standalone: true,
  imports: [RouterLink, MatButtonModule, MatIconModule, TranslateModule],
  template: `
    <div
      class="min-h-screen flex flex-col items-center justify-center text-center px-4"
      style="background: var(--bg-primary);"
    >
      <p
        class="text-8xl font-bold font-mono mb-2"
        style="color: rgba(245, 158, 11, 0.3);"
      >403</p>
      <h1 class="text-2xl font-semibold text-primary mb-2">
        {{ 'ERROR.FORBIDDEN_TITLE' | translate }}
      </h1>
      <p class="text-muted mb-8 max-w-md">
        {{ 'ERROR.FORBIDDEN_MESSAGE' | translate }}
      </p>
      <a mat-flat-button color="primary" routerLink="/app/dashboard">
        <mat-icon>home</mat-icon>
        {{ 'ERROR.GO_HOME' | translate }}
      </a>
    </div>
  `,
})
export class ForbiddenComponent {}
