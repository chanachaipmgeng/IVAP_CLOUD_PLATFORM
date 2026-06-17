import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { TranslateModule } from '@ngx-translate/core';
import { MatIconModule } from '@angular/material/icon';

/**
 * Reusable page header for tenant + superadmin pages.
 *
 * Slots (`ng-content[select]`):
 *  - `actions` — right-side primary/secondary buttons
 *  - `live` — small status pill beside the title (e.g. LIVE badge)
 *  - `meta` — secondary row under the subtitle
 */
@Component({
  selector: 'app-page-header',
  standalone: true,
  imports: [TranslateModule, MatIconModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <header class="page-header">
      <div class="page-header-title min-w-0">
        <div class="flex flex-wrap items-center gap-x-3 gap-y-1">
          @if (icon()) {
            <span
              class="icon-tile icon-tile--sm w-9 h-9 rounded-xl shrink-0"
              style="background: rgba(6, 182, 212, 0.12); color: var(--accent-cyan);"
            >
              <mat-icon>{{ icon() }}</mat-icon>
            </span>
          }
          <h1 class="page-title m-0 truncate">
            {{ titleKey() ? (titleKey()! | translate) : title() }}
          </h1>
          <ng-content select="[live]" />
        </div>
        @if (subtitleKey() || subtitle()) {
          <p class="page-subtitle mt-1 max-w-3xl">
            {{ subtitleKey() ? (subtitleKey()! | translate) : subtitle() }}
          </p>
        }
        <ng-content select="[meta]" />
      </div>

      <div class="page-header-actions">
        <ng-content select="[actions]" />
      </div>
    </header>
  `,
})
export class PageHeaderComponent {
  readonly titleKey = input<string | undefined>();
  readonly title = input('');
  readonly subtitleKey = input<string | undefined>();
  readonly subtitle = input('');
  readonly icon = input('');
}
