import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';

/**
 * Header for **detail pages** — a back arrow beside a compact title, with
 * projected subtitle/actions. Complements `app-page-header` (list/hub pages);
 * use this when the screen drills into one record and needs a back affordance.
 *
 * Slots (`ng-content[select]`):
 *  - `title`    — title text/markup (rendered inside the compact `<h1>`)
 *  - `subtitle` — secondary line(s) under the title
 *  - `actions`  — right-side buttons
 */
@Component({
  selector: 'app-detail-header',
  standalone: true,
  imports: [RouterLink, MatButtonModule, MatIconModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <header class="page-header">
      <div class="page-header-title min-w-0 flex-1">
        <div class="flex items-center gap-3 min-w-0">
          <a
            mat-icon-button
            [routerLink]="backLink()"
            [attr.aria-label]="backAriaLabel() || null"
            class="shrink-0"
          >
            <mat-icon>arrow_back</mat-icon>
          </a>
          <div class="min-w-0">
            <h1 class="page-title page-title--compact m-0 truncate">
              <ng-content select="[title]" />
            </h1>
            <ng-content select="[subtitle]" />
          </div>
        </div>
      </div>
      <div class="page-header-actions">
        <ng-content select="[actions]" />
      </div>
    </header>
  `,
})
export class DetailHeaderComponent {
  /** routerLink target for the back arrow (string path or commands array). */
  readonly backLink = input.required<string | readonly unknown[]>();
  readonly backAriaLabel = input('');
}
