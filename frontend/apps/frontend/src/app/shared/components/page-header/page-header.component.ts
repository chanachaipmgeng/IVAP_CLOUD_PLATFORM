import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { TranslateModule } from '@ngx-translate/core';
import { MatIconModule } from '@angular/material/icon';

/**
 * Reusable page header for tenant + superadmin pages.
 *
 * Slots (`ng-content[select]`):
 *  - `breadcrumb` — small breadcrumb row above title
 *  - `actions` — right-side primary/secondary buttons
 *  - `live` — small status pill (e.g. "LIVE" / "CONNECTING")
 *  - `meta` — secondary status row under the subtitle
 *
 * Inputs: prefer translate keys via `titleKey` / `subtitleKey`. Raw strings
 * are honored if a key is omitted (`title` / `subtitle`).
 */
@Component({
  selector: 'app-page-header',
  standalone: true,
  imports: [TranslateModule, MatIconModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <header class="space-y-3">
      <ng-content select="[breadcrumb]"></ng-content>

      <div class="flex items-start justify-between flex-wrap gap-4">
        <div class="min-w-0 flex-1">
          <div class="flex items-center gap-3 flex-wrap">
            @if (icon()) {
              <span
                class="icon-tile icon-tile--sm w-9 h-9 rounded-xl"
                style="background: rgba(6, 182, 212, 0.12); color: var(--accent-cyan);"
              >
                <mat-icon>{{ icon() }}</mat-icon>
              </span>
            }
            <h1 class="text-2xl font-bold tracking-tight text-primary truncate">
              {{ titleKey() ? (titleKey()! | translate) : title() }}
            </h1>
            <ng-content select="[live]"></ng-content>
          </div>
          @if (subtitleKey() || subtitle()) {
            <p class="text-sm mt-1.5 max-w-3xl leading-relaxed text-muted">
              {{ subtitleKey() ? (subtitleKey()! | translate) : subtitle() }}
            </p>
          }
          <ng-content select="[meta]"></ng-content>
        </div>

        <div class="flex items-center gap-2 flex-wrap">
          <ng-content select="[actions]"></ng-content>
        </div>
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
