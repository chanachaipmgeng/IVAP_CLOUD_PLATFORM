import { ChangeDetectionStrategy, Component, Input } from '@angular/core';
import { TranslateModule } from '@ngx-translate/core';
import { MatIconModule } from '@angular/material/icon';

/**
 * Polished empty state. Replaces the older `empty-state` component which
 * defaulted to hard-coded Thai strings. Always pass translate keys.
 *
 * Slot a CTA via `<ng-content>` (e.g. "Create your first camera" button).
 */
@Component({
  selector: 'app-data-empty',
  standalone: true,
  imports: [TranslateModule, MatIconModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div
      class="flex flex-col items-center justify-center text-center"
      [class.py-16]="size === 'lg'"
      [class.py-10]="size === 'md'"
      [class.py-6]="size === 'sm'"
      role="status"
      aria-live="polite"
    >
      <div
        class="rounded-full flex items-center justify-center mb-4 border"
        [class.w-20]="size !== 'sm'"
        [class.h-20]="size !== 'sm'"
        [class.w-14]="size === 'sm'"
        [class.h-14]="size === 'sm'"
        style="background: rgba(6, 182, 212, 0.06); border-color: rgba(6, 182, 212, 0.2);"
      >
        <mat-icon
          class="!w-9 !h-9"
          [class.!text-4xl]="size !== 'sm'"
          [class.!text-2xl]="size === 'sm'"
          style="color: var(--accent-cyan);"
        >{{ icon }}</mat-icon>
      </div>
      <h3 class="text-lg font-semibold text-primary mb-1">
        {{ titleKey ? (titleKey | translate) : title }}
      </h3>
      @if (subtitleKey || subtitle) {
        <p class="text-sm text-muted max-w-md leading-relaxed">
          {{ subtitleKey ? (subtitleKey | translate) : subtitle }}
        </p>
      }
      <div class="mt-5 flex items-center gap-2 flex-wrap justify-center">
        <ng-content></ng-content>
      </div>
    </div>
  `,
})
export class DataEmptyComponent {
  @Input() icon = 'inbox';
  @Input() titleKey?: string;
  @Input() title = '';
  @Input() subtitleKey?: string;
  @Input() subtitle = '';
  @Input() size: 'sm' | 'md' | 'lg' = 'md';
}
