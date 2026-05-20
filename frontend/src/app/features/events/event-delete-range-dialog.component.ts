import { Component, inject } from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { TranslateModule } from '@ngx-translate/core';

export interface EventDeleteRangeDialogData {
  /** Shown so the user knows list filters still apply. */
  filterSummary: string;
}

@Component({
  selector: 'app-event-delete-range-dialog',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    MatDialogModule,
    MatButtonModule,
    MatFormFieldModule,
    MatInputModule,
    MatCheckboxModule,
    TranslateModule,
  ],
  template: `
    <h2 mat-dialog-title style="color: var(--text-primary);">
      {{ 'EVENTS.DELETE_RANGE_TITLE' | translate }}
    </h2>
    <mat-dialog-content class="!min-w-[min(100%,320px)]">
      <p class="text-sm mb-4 leading-relaxed" style="color: var(--text-muted);">
        {{ 'EVENTS.DELETE_RANGE_HINT' | translate }}
      </p>
      <p class="text-xs mb-4 font-mono break-words" style="color: var(--text-secondary);">
        {{ data.filterSummary }}
      </p>
      <form [formGroup]="form" class="flex flex-col gap-3">
        <mat-form-field appearance="outline" class="w-full">
          <mat-label>{{ 'EVENTS.DELETE_RANGE_START' | translate }}</mat-label>
          <input matInput type="datetime-local" formControlName="start" />
        </mat-form-field>
        <mat-form-field appearance="outline" class="w-full">
          <mat-label>{{ 'EVENTS.DELETE_RANGE_END' | translate }}</mat-label>
          <input matInput type="datetime-local" formControlName="end" />
        </mat-form-field>
        <mat-checkbox formControlName="deleteMedia" color="primary">
          {{ 'EVENTS.DELETE_RANGE_MEDIA' | translate }}
        </mat-checkbox>
      </form>
    </mat-dialog-content>
    <mat-dialog-actions align="end" class="gap-2">
      <button mat-button mat-dialog-close style="color: var(--text-muted);">
        {{ 'COMMON.CANCEL' | translate }}
      </button>
      <button
        mat-flat-button
        color="warn"
        [disabled]="form.invalid"
        (click)="confirm()"
      >
        {{ 'EVENTS.DELETE_RANGE_CONFIRM' | translate }}
      </button>
    </mat-dialog-actions>
  `,
})
export class EventDeleteRangeDialogComponent {
  data: EventDeleteRangeDialogData = inject(MAT_DIALOG_DATA);
  private dialogRef = inject(MatDialogRef<EventDeleteRangeDialogComponent>);

  form = new FormGroup({
    start: new FormControl('', { nonNullable: true, validators: [Validators.required] }),
    end: new FormControl('', { nonNullable: true, validators: [Validators.required] }),
    deleteMedia: new FormControl(true, { nonNullable: true }),
  });

  confirm(): void {
    if (this.form.invalid) return;
    const start = this.form.controls.start.value;
    const end = this.form.controls.end.value;
    this.dialogRef.close({
      start_date: start ? new Date(start).toISOString() : undefined,
      end_date: end ? new Date(end).toISOString() : undefined,
      delete_media: this.form.controls.deleteMedia.value,
    });
  }
}
