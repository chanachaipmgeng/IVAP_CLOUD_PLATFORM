import { Component, inject } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { TranslateModule } from '@ngx-translate/core';
import { IvapFormFieldDirective } from '../ivap-form-field/ivap-form-field.directive';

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
  host: { class: 'ivap-m3-native block' },
  imports: [
    ReactiveFormsModule,
    MatDialogModule,
    MatButtonModule,
    MatFormFieldModule,
    IvapFormFieldDirective,
    MatInputModule,
    MatSlideToggleModule,
    TranslateModule,
  ],
  template: `
    <h2 mat-dialog-title>{{ data.titleKey | translate }}</h2>
    <mat-dialog-content>
      <form [formGroup]="form" class="flex flex-col gap-4 mt-2 min-w-[280px]">
        <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
          <mat-label>{{ 'ENTERPRISE.SAVED_VIEW_NAME' | translate }}</mat-label>
          <input matInput formControlName="name" />
        </mat-form-field>
        <mat-slide-toggle formControlName="is_shared">{{ 'ENTERPRISE.SAVED_VIEW_SHARED' | translate }}</mat-slide-toggle>
      </form>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-stroked-button mat-dialog-close>{{ 'COMMON.CANCEL' | translate }}</button>
      <button mat-flat-button color="primary" (click)="submit()" [disabled]="form.invalid">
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
