import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { CommonModule } from '@angular/common';
import { TranslateModule } from '@ngx-translate/core';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatCheckboxModule } from '@angular/material/checkbox';

/**
 * Selection toolbar used by list pages once one or more rows are picked.
 *
 * Slot `actions` for primary/destructive bulk buttons. The bar handles
 * `select-all` + indeterminate UX so callers only emit the toggle.
 */
@Component({
  selector: 'app-bulk-action-bar',
  standalone: true,
  imports: [CommonModule, TranslateModule, MatButtonModule, MatIconModule, MatCheckboxModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (selectedCount() > 0) {
      <div
        class="flex flex-wrap items-center justify-between gap-3 rounded-xl px-4 py-3 mb-3 border"
        style="background: rgba(6, 182, 212, 0.06); border-color: rgba(6, 182, 212, 0.25);"
        role="region"
        [attr.aria-label]="'BULK.SELECTED_REGION' | translate"
      >
        <div class="flex items-center gap-3 text-sm text-primary">
          <mat-checkbox
            color="primary"
            [checked]="allSelected()"
            [indeterminate]="someSelected()"
            (change)="toggleAll.emit($event.checked)"
            [attr.aria-label]="'BULK.SELECT_ALL' | translate"
          ></mat-checkbox>
          <span class="font-medium" aria-live="polite">
            {{ 'BULK.SELECTED_N' | translate: { n: selectedCount(), total: total() } }}
          </span>
          <button
            type="button"
            class="text-xs underline text-muted hover:text-primary"
            (click)="clear.emit()"
          >
            {{ 'BULK.CLEAR' | translate }}
          </button>
        </div>
        <div class="flex items-center gap-2 flex-wrap">
          <ng-content select="[actions]"></ng-content>
        </div>
      </div>
    }
  `,
})
export class BulkActionBarComponent {
  readonly selectedCount = input(0);
  readonly total = input(0);
  readonly allSelected = input(false);
  readonly someSelected = input(false);
  readonly toggleAll = output<boolean>();
  readonly clear = output<void>();
}
