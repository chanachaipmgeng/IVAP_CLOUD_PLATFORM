import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  input,
  output,
  inject,
  signal,
} from '@angular/core';
import { CommonModule } from '@angular/common';
import { TranslateModule } from '@ngx-translate/core';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatMenuModule } from '@angular/material/menu';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatTooltipModule } from '@angular/material/tooltip';
import { UiPrefsService, TableDensity } from '../../../core/services/ui-prefs.service';

export interface DataTableColumn {
  /** Stable id (matches `matColumnDef`). */
  id: string;
  /** Translate key for the column header (used in chooser too). */
  labelKey?: string;
  label?: string;
  /** Columns marked `required: true` cannot be hidden. */
  required?: boolean;
}

/**
 * Lightweight toolbar that ships with every enterprise table.
 * Provides: density toggle + column visibility chooser + reset button.
 * Persists choices to `localStorage` via `UiPrefsService` using `tableId`.
 */
@Component({
  selector: 'app-data-table-toolbar',
  standalone: true,
  imports: [
    CommonModule,
    TranslateModule,
    MatButtonModule,
    MatIconModule,
    MatMenuModule,
    MatCheckboxModule,
    MatTooltipModule,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="flex items-center gap-1">
      <ng-content></ng-content>

      <button
        mat-icon-button
        type="button"
        [matTooltip]="('TABLE.TOGGLE_DENSITY' | translate)"
        [attr.aria-label]="'TABLE.TOGGLE_DENSITY' | translate"
        (click)="prefs.toggleDensity()"
      >
        <mat-icon>{{
          prefs.isCompact() ? 'density_medium' : 'density_small'
        }}</mat-icon>
      </button>

      @if (columns().length > 0) {
        <button
          mat-icon-button
          type="button"
          [matMenuTriggerFor]="colMenu"
          [matTooltip]="('TABLE.COLUMNS' | translate)"
          [attr.aria-label]="'TABLE.COLUMNS' | translate"
        >
          <mat-icon>view_column</mat-icon>
        </button>
        <mat-menu #colMenu="matMenu" class="!min-w-[220px]">
          <div class="px-3 py-2 text-xs font-semibold text-muted uppercase">
            {{ 'TABLE.COLUMNS' | translate }}
          </div>
          @for (c of columns(); track c.id) {
            <button
              mat-menu-item
              type="button"
              [disabled]="c.required"
              (click)="$event.stopPropagation(); toggleColumn(c.id)"
            >
              <mat-checkbox
                color="primary"
                [checked]="isVisible(c.id)"
                [disabled]="c.required"
                (click)="$event.stopPropagation()"
                (change)="toggleColumn(c.id)"
              >
                {{ c.labelKey ? (c.labelKey | translate) : c.label || c.id }}
              </mat-checkbox>
            </button>
          }
          <div class="border-t my-1" style="border-color: var(--border-color);"></div>
          <button mat-menu-item type="button" (click)="reset()">
            <mat-icon>restart_alt</mat-icon>
            <span>{{ 'TABLE.RESET' | translate }}</span>
          </button>
        </mat-menu>
      }
    </div>
  `,
})
export class DataTableToolbarComponent implements OnInit {
  protected readonly prefs = inject(UiPrefsService);

  readonly tableId = input('default');
  readonly columns = input<DataTableColumn[]>([]);
  readonly visibleColumns = input<string[]>([]);

  readonly visibleColumnsChange = output<string[]>();
  readonly densityChange = output<TableDensity>();

  /** Internal mutable copy of visible columns (since input() is readonly). */
  private _visibleColumns: string[] = [];

  ngOnInit(): void {
    this._visibleColumns = [...this.visibleColumns()];
    const persisted = this.prefs.getColumns(this.tableId());
    if (persisted && persisted.length > 0) {
      const allowed = persisted.filter((id) => this.columns().some((c) => c.id === id));
      // Ensure required columns remain visible.
      const required = this.columns().filter((c) => c.required).map((c) => c.id);
      const merged = Array.from(new Set([...required, ...allowed]));
      this._visibleColumns = merged;
      this.visibleColumnsChange.emit(merged);
    }
  }

  isVisible(id: string): boolean {
    return this._visibleColumns.includes(id);
  }

  toggleColumn(id: string): void {
    const col = this.columns().find((c) => c.id === id);
    if (col?.required) return;
    const next = this.isVisible(id)
      ? this._visibleColumns.filter((c) => c !== id)
      : [...this._visibleColumns, id];
    // Preserve the order defined by `columns`.
    const ordered = this.columns().filter((c) => next.includes(c.id)).map((c) => c.id);
    this._visibleColumns = ordered;
    this.prefs.setColumns(this.tableId(), ordered);
    this.visibleColumnsChange.emit(ordered);
  }

  reset(): void {
    const all = this.columns().map((c) => c.id);
    this._visibleColumns = all;
    this.prefs.clearColumns(this.tableId());
    this.visibleColumnsChange.emit(all);
  }
}
