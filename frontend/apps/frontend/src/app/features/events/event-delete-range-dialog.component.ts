import { Component, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ToastrService } from 'ngx-toastr';

import { EVENT_DELETE_RANGE_PROFILE } from '../../core/config/date-range-filter.config';
import {
  DateRangePreset,
  resolveActiveBounds,
} from '../../core/utils/date-range';
import {
  DateRangeFilterChange,
  DateRangeFilterComponent,
} from '../../shared/components/date-range-filter/date-range-filter.component';

export interface EventDeleteRangeDialogData {
  /** Shown so the user knows list filters still apply. */
  filterSummary: string;
  initialPreset?: DateRangePreset;
  initialStartDate?: Date | null;
  initialEndDate?: Date | null;
}

@Component({
  selector: 'app-event-delete-range-dialog',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    MatDialogModule,
    MatButtonModule,
    MatCheckboxModule,
    TranslateModule,
    DateRangeFilterComponent,
  ],
  template: `
    <h2 mat-dialog-title style="color: var(--text-primary);">
      {{ 'EVENTS.DELETE_RANGE_TITLE' | translate }}
    </h2>
    <mat-dialog-content class="!min-w-[min(100%,360px)]">
      <p class="text-sm mb-4 leading-relaxed" style="color: var(--text-muted);">
        {{ 'EVENTS.DELETE_RANGE_HINT' | translate }}
      </p>
      <p class="text-xs mb-4 font-mono break-words" style="color: var(--text-secondary);">
        {{ data.filterSummary }}
      </p>

      <app-date-range-filter
        [profile]="deleteRangeProfile"
        [preset]="datePreset()"
        [startDate]="dateStart()"
        [endDate]="dateEnd()"
        [compact]="true"
        hintKey="EVENTS.DELETE_RANGE_DATE_HINT"
        (rangeChange)="onDateRangeChange($event)"
      />

      <mat-checkbox
        class="mt-4 block"
        [checked]="deleteMedia()"
        (change)="deleteMedia.set($event.checked)"
        color="primary"
      >
        {{ 'EVENTS.DELETE_RANGE_MEDIA' | translate }}
      </mat-checkbox>
    </mat-dialog-content>
    <mat-dialog-actions align="end" class="gap-2">
      <button mat-stroked-button mat-dialog-close style="color: var(--text-muted);">
        {{ 'COMMON.CANCEL' | translate }}
      </button>
      <button mat-flat-button color="warn" [disabled]="!canConfirm()" (click)="confirm()">
        {{ 'EVENTS.DELETE_RANGE_CONFIRM' | translate }}
      </button>
    </mat-dialog-actions>
  `,
})
export class EventDeleteRangeDialogComponent {
  data: EventDeleteRangeDialogData = inject(MAT_DIALOG_DATA);
  private dialogRef = inject(MatDialogRef<EventDeleteRangeDialogComponent>);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  readonly deleteRangeProfile = EVENT_DELETE_RANGE_PROFILE;

  datePreset = signal<DateRangePreset>(this.data.initialPreset ?? '30');
  dateStart = signal<Date | null>(this.data.initialStartDate ?? null);
  dateEnd = signal<Date | null>(this.data.initialEndDate ?? null);
  deleteMedia = signal(true);

  private lastBounds = signal(
    resolveActiveBounds(
      this.data.initialPreset ?? EVENT_DELETE_RANGE_PROFILE.defaultPreset,
      this.data.initialStartDate ?? null,
      this.data.initialEndDate ?? null,
    ),
  );

  onDateRangeChange(change: DateRangeFilterChange): void {
    this.datePreset.set(change.preset);
    this.dateStart.set(change.startDate);
    this.dateEnd.set(change.endDate);
    this.lastBounds.set(change.bounds);
  }

  canConfirm(): boolean {
    return !!this.lastBounds();
  }

  confirm(): void {
    const bounds =
      this.lastBounds() ??
      resolveActiveBounds(this.datePreset(), this.dateStart(), this.dateEnd());
    if (!bounds) {
      this.toastr.warning(this.translate.instant('EVENTS.DELETE_RANGE_PICK_DATES'));
      return;
    }
    this.dialogRef.close({
      start_date: bounds.start.toISOString(),
      end_date: bounds.end.toISOString(),
      delete_media: this.deleteMedia(),
    });
  }
}
