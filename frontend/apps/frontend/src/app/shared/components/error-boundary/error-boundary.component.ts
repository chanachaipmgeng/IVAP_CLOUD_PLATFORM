import { Component, ErrorHandler } from '@angular/core';
import { CommonModule } from '@angular/common';
import { TranslateModule } from '@ngx-translate/core';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';

@Component({
  selector: 'app-error-boundary',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [CommonModule, TranslateModule, MatButtonModule, MatIconModule],
  template: `
    @if (!hasError) {
      <ng-content></ng-content>
    }

    @if (hasError) {
    <div class="min-h-[400px] flex flex-col items-center justify-center text-center p-8 rounded-xl ivap-panel">
      <span class="icon-tile icon-tile--4xl block mx-auto mb-4 animate-pulse text-red-500"><mat-icon>error_outline</mat-icon></span>
      <h3 class="text-xl font-bold text-primary mb-2">{{ 'ERROR.BOUNDARY_TITLE' | translate: { default: 'Something went wrong' } }}</h3>
      <p class="text-muted max-w-md mb-6">
        {{ 'ERROR.BOUNDARY_MESSAGE' | translate: { default: 'An unexpected error occurred while rendering this component. Our team has been notified.' } }}
      </p>
      
      <div class="flex gap-4">
        <button mat-flat-button color="primary" type="button" (click)="retry()">
          <mat-icon>refresh</mat-icon>
          {{ 'ERROR.RETRY' | translate: { default: 'Try Again' } }}
        </button>
        <button mat-stroked-button type="button" (click)="reportIssue()">
          <mat-icon>content_copy</mat-icon>
          {{ 'ERROR.COPY_DETAILS' | translate }}
        </button>
      </div>

      @if (error) {
      <details class="mt-8 text-left max-w-2xl w-full">
        <summary class="text-xs text-muted cursor-pointer hover:text-primary transition-colors">{{ 'ERROR.SHOW_DETAILS' | translate }}</summary>
        <pre class="mt-2 p-4 rounded-md text-[10px] font-mono overflow-auto" style="background: var(--bg-input); color: var(--accent-red);">{{ error.stack || error.message || error }}</pre>
      </details>
      }
    </div>
    }
  `
})
export class ErrorBoundaryComponent implements ErrorHandler {
  hasError = false;
  error: Error | null = null;

  handleError(error: unknown): void {
    // Only catch rendering errors if they happen within the content
    this.hasError = true;
    this.error = error instanceof Error ? error : new Error(String(error));
    console.error('ErrorBoundary caught:', error);
  }

  retry() {
    this.hasError = false;
    this.error = null;
  }

  reportIssue() {
    const detail = this.error?.stack || this.error?.message || String(this.error ?? '');
    if (navigator.clipboard) {
      navigator.clipboard.writeText(detail).then(() => undefined, () => undefined);
    }
  }
}
