import { ChangeDetectionStrategy, Component, EventEmitter, Input, Output } from '@angular/core';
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
      class="rounded-xl p-3 border flex flex-wrap items-center gap-3"
      style="background: var(--bg-card); border-color: var(--border-color);"
    >
      <div class="flex items-center gap-2 flex-1 min-w-[180px]">
        <mat-icon class="!text-base text-muted">search</mat-icon>
        <input
          type="search"
          [placeholder]="(searchPlaceholderKey | translate) || searchPlaceholder"
          [ngModel]="searchValue"
          (ngModelChange)="onSearch($event)"
          class="bg-transparent border-0 outline-none text-sm text-primary w-full"
          [attr.aria-label]="(searchPlaceholderKey | translate) || searchPlaceholder"
        />
      </div>

      @if (chips.length > 0) {
        <div class="flex items-center gap-2 flex-wrap">
          @for (chip of chips; track chip.key) {
            <span
              class="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium border"
              style="background: rgba(6, 182, 212, 0.08); border-color: rgba(6, 182, 212, 0.3); color: var(--accent-cyan);"
            >
              {{ chip.labelKey ? (chip.labelKey | translate) : chip.label }}
              @if (chip.value !== undefined && chip.value !== null && chip.value !== '') {
                <span class="text-primary">: {{ chip.value }}</span>
              }
              @if (chip.removable !== false) {
                <button
                  type="button"
                  class="-mr-1 ml-1 rounded-full hover:bg-white/10 p-0.5"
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
  @Input() searchValue = '';
  @Input() searchPlaceholder = '';
  @Input() searchPlaceholderKey = '';
  @Input() chips: FilterChip[] = [];

  @Output() search = new EventEmitter<string>();
  @Output() remove = new EventEmitter<string>();
  @Output() clearAll = new EventEmitter<void>();

  onSearch(value: string): void {
    this.searchValue = value;
    this.search.emit(value);
  }
}
