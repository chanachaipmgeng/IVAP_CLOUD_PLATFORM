import { Component, Input, Output, EventEmitter } from '@angular/core';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { TranslateModule } from '@ngx-translate/core';
import { CommonModule } from '@angular/common';

@Component({
  selector: 'app-empty-state',
  standalone: true,
  imports: [MatIconModule, MatButtonModule, TranslateModule, CommonModule],
  template: `
    <div class="flex flex-col items-center justify-center py-16 text-center">
      <div
        class="w-16 h-16 rounded-2xl flex items-center justify-center mb-4"
        style="background: rgba(6, 182, 212, 0.1);"
      >
        <mat-icon class="!text-3xl !w-8 !h-8" style="color: var(--accent-cyan);">{{ icon }}</mat-icon>
      </div>
      <h3 class="text-lg font-semibold text-primary mb-1">{{ title }}</h3>
      @if (subtitle) {
        <p class="text-sm text-muted max-w-sm">{{ subtitle }}</p>
      }
      <div class="mt-4 flex flex-col items-center gap-3">
        <ng-content></ng-content>
        <button *ngIf="retry.observed" mat-stroked-button class="btn-cyber-secondary" (click)="retry.emit()">
          <mat-icon>refresh</mat-icon>
          {{ 'ERROR.RETRY' | translate: { default: 'Try Again' } }}
        </button>
      </div>
    </div>
  `,
})
export class EmptyStateComponent {
  @Input() icon = 'inbox';
  @Input() title = '';
  @Input() subtitle = '';
  @Output() retry = new EventEmitter<void>();
}
