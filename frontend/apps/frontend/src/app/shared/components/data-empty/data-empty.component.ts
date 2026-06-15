import { ChangeDetectionStrategy, Component, input } from '@angular/core';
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
      [class.py-16]="size() === 'lg'"
      [class.py-10]="size() === 'md'"
      [class.py-6]="size() === 'sm'"
      role="status"
      aria-live="polite"
    >
      <div
        class="icon-tile rounded-full mb-4 border"
        [class.icon-tile--2xl]="size() !== 'sm'"
        [class.icon-tile--md]="size() === 'sm'"
        [class.w-20]="size() !== 'sm'"
        [class.h-20]="size() !== 'sm'"
        [class.w-14]="size() === 'sm'"
        [class.h-14]="size() === 'sm'"
        style="background: rgba(6, 182, 212, 0.06); border-color: rgba(6, 182, 212, 0.2);"
      >
        <mat-icon style="color: var(--accent-cyan);">{{ icon() }}</mat-icon>
      </div>
      <h3 class="text-lg font-semibold text-primary mb-1">
        {{ titleKey() ? (titleKey()! | translate) : title() }}
      </h3>
      @if (subtitleKey() || subtitle()) {
        <p class="text-sm text-muted max-w-md leading-relaxed">
          {{ subtitleKey() ? (subtitleKey()! | translate) : subtitle() }}
        </p>
      }
      <div class="mt-5 flex items-center gap-2 flex-wrap justify-center">
        <ng-content></ng-content>
      </div>
    </div>
  `,
})
export class DataEmptyComponent {
  readonly icon = input('inbox');
  readonly titleKey = input<string | undefined>();
  readonly title = input('');
  readonly subtitleKey = input<string | undefined>();
  readonly subtitle = input('');
  readonly size = input<'sm' | 'md' | 'lg'>('md');
}
