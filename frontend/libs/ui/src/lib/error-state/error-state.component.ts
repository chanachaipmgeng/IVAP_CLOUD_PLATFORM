import { NgClass } from '@angular/common';
import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';

/**
 * Standard list/page error surface — pairs with `app-empty-state`.
 * Prefer i18n keys via titleKey/subtitleKey; raw title/subtitle are fallbacks.
 */
@Component({
  selector: 'app-error-state',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [NgClass, MatIconModule, MatButtonModule, TranslateModule],
  template: `
    <div
      class="flex flex-col items-center justify-center text-center"
      role="alert"
      [ngClass]="compact() ? 'py-6' : 'py-16'"
    >
      <div
        class="icon-tile rounded-2xl mb-3"
        style="background: color-mix(in srgb, var(--accent-red) 12%, transparent);"
        [ngClass]="compact() ? 'icon-tile--lg w-12 h-12' : 'icon-tile--2xl w-16 h-16 mb-4'"
      >
        <mat-icon style="color: var(--accent-red);">{{ icon() }}</mat-icon>
      </div>
      <h3
        class="font-semibold text-primary mb-1 m-0"
        [ngClass]="compact() ? 'text-sm' : 'text-lg'"
      >
        {{ titleKey() ? (titleKey()! | translate) : title() }}
      </h3>
      @if (subtitleKey() || subtitle()) {
        <p class="text-muted max-w-sm m-0" [ngClass]="compact() ? 'text-xs leading-relaxed' : 'text-sm'">
          {{ subtitleKey() ? (subtitleKey()! | translate) : subtitle() }}
        </p>
      }
      <div class="mt-4 flex flex-col items-center gap-3">
        @if (showRetry()) {
          <button mat-stroked-button type="button" (click)="retry.emit()">
            <mat-icon class="!text-lg mr-1">refresh</mat-icon>
            {{ retryKey() | translate }}
          </button>
        }
        <ng-content></ng-content>
      </div>
    </div>
  `,
})
export class ErrorStateComponent {
  readonly icon = input('error_outline');
  readonly title = input('');
  readonly subtitle = input('');
  readonly titleKey = input<string | undefined>('COMMON.LOAD_FAILED_TITLE');
  readonly subtitleKey = input<string | undefined>('COMMON.LOAD_FAILED_SUBTITLE');
  readonly retryKey = input('COMMON.RETRY');
  readonly showRetry = input(true);
  readonly compact = input(false);
  readonly retry = output<void>();
}
