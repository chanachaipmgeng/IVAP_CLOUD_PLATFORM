import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { TranslateModule } from '@ngx-translate/core';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { MatChipsModule } from '@angular/material/chips';

export interface FilterChip {
  key: string;
  labelKey?: string;
  label?: string;
  value?: string;
  removable?: boolean;
}

/**
 * Filter bar with search input + chip filters + clear-all action.
 * Page owners drive state — this component is purely presentational and
 * emits `(search)`, `(remove)`, `(clearAll)`.
 *
 * `[chips]` are the currently-applied filters, `[suggested]` are quick
 * shortcuts the page wants to expose.
 */
@Component({
  selector: 'app-filter-bar',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    CommonModule,
    FormsModule,
    TranslateModule,
    MatIconModule,
    MatButtonModule,
    MatChipsModule,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div
      class="ivap-panel rounded-xl p-3 flex flex-wrap items-center gap-3"
    >
      <div class="flex items-center gap-2 flex-1 min-w-[180px]">
        <mat-icon class="!text-base text-muted">search</mat-icon>
        <input
          type="search"
          [placeholder]="(searchPlaceholderKey() | translate) || searchPlaceholder()"
          [ngModel]="searchValue()"
          (ngModelChange)="onSearch($event)"
          class="bg-transparent border-0 outline-none text-sm text-primary w-full"
          [attr.aria-label]="(searchPlaceholderKey() | translate) || searchPlaceholder()"
        />
      </div>

      @if (chips().length > 0) {
        <div class="flex items-center gap-2 flex-wrap">
          @for (chip of chips(); track chip.key) {
            <span
              class="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium border"
              style="background: var(--mat-sys-surface-container-high); border-color: var(--mat-sys-outline-variant); color: var(--mat-sys-primary);"
            >
              {{ chip.labelKey ? (chip.labelKey | translate) : chip.label }}
              @if (chip.value !== undefined && chip.value !== null && chip.value !== '') {
                <span class="text-primary">: {{ chip.value }}</span>
              }
              @if (chip.removable !== false) {
                <button
                  type="button"
                  class="-mr-1 ml-1 rounded-full hover-row p-0.5"
                  (click)="remove.emit(chip.key)"
                  [attr.aria-label]="'FILTER.REMOVE' | translate"
                >
                  <mat-icon class="!text-sm !w-4 !h-4">close</mat-icon>
                </button>
              }
            </span>
          }
          <button
            type="button"
            class="text-xs underline text-muted hover:text-primary"
            (click)="clearAll.emit()"
          >
            {{ 'FILTER.CLEAR_ALL' | translate }}
          </button>
        </div>
      }

      <ng-content select="[trailing]"></ng-content>
    </div>
  `,
})
export class FilterBarComponent {
  readonly searchValue = input('');
  readonly searchPlaceholder = input('');
  readonly searchPlaceholderKey = input('');
  readonly chips = input<FilterChip[]>([]);

  readonly search = output<string>();
  readonly remove = output<string>();
  readonly clearAll = output<void>();

  protected _searchValue = '';

  onSearch(value: string): void {
    this._searchValue = value;
    this.search.emit(value);
  }
}
