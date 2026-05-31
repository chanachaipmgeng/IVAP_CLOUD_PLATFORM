import { Component, inject } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { TranslateModule } from '@ngx-translate/core';

export interface SavedViewNameDialogData {
  titleKey: string;
  defaultName?: string;
}

export interface SavedViewNameDialogResult {
  name: string;
  is_shared: boolean;
}

@Component({
  selector: 'app-saved-view-name-dialog',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    MatDialogModule,
    MatButtonModule,
    MatFormFieldModule,
    MatInputModule,
    MatSlideToggleModule,
    TranslateModule,
  ],
  template: `
    <h2 mat-dialog-title style="color: var(--text-primary);">{{ data.titleKey | translate }}</h2>
    <mat-dialog-content>
      <form [formGroup]="form" class="flex flex-col gap-4 mt-2 min-w-[280px]">
        <mat-form-field appearance="outline">
          <mat-label>{{ 'ENTERPRISE.SAVED_VIEW_NAME' | translate }}</mat-label>
          <input matInput formControlName="name" />
        </mat-form-field>
        <mat-slide-toggle formControlName="is_shared">{{ 'ENTERPRISE.SAVED_VIEW_SHARED' | translate }}</mat-slide-toggle>
      </form>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-button mat-dialog-close style="color: var(--text-muted);">{{ 'COMMON.CANCEL' | translate }}</button>
      <button mat-flat-button (click)="submit()" [disabled]="form.invalid" class="!rounded-xl"
        style="background: linear-gradient(135deg, var(--accent-cyan), var(--accent-blue)) !important; color: white !important;">
        {{ 'COMMON.SAVE' | translate }}
      </button>
    </mat-dialog-actions>
  `,
})
export class SavedViewNameDialogComponent {
  private fb = inject(FormBuilder);
  private dialogRef = inject(MatDialogRef<SavedViewNameDialogComponent, SavedViewNameDialogResult>);
  data: SavedViewNameDialogData = inject(MAT_DIALOG_DATA);

  form = this.fb.nonNullable.group({
    name: [this.data.defaultName ?? '', Validators.required],
    is_shared: [false],
  });

  submit(): void {
    if (this.form.invalid) return;
    const v = this.form.getRawValue();
    this.dialogRef.close({ name: v.name.trim(), is_shared: v.is_shared });
  }
}
