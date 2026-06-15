import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatDialogRef, MatDialogModule } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatButtonModule } from '@angular/material/button';
import { ToastrService } from 'ngx-toastr';
import { AIStudioService } from '../../../core/services/ai-studio.service';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { IvapFormFieldDirective } from '../../../shared/components/ivap-form-field/ivap-form-field.directive';

@Component({
  selector: 'app-dataset-create-dialog',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [ReactiveFormsModule, MatDialogModule, MatFormFieldModule, MatInputModule, MatButtonModule, TranslateModule, IvapFormFieldDirective],
  template: `
    <h2 mat-dialog-title style="color: var(--text-primary);">{{ 'AI_STUDIO.CREATE_TITLE' | translate }}</h2>
    <mat-dialog-content>
      <form [formGroup]="form" class="flex flex-col gap-4 mt-2">
        <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
          <mat-label>{{ 'AI_STUDIO.CREATE_NAME' | translate }}</mat-label>
          <input matInput formControlName="name" [placeholder]="'AI_STUDIO.CREATE_PLACEHOLDER_NAME' | translate" />
        </mat-form-field>
        <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
          <mat-label>{{ 'AI_STUDIO.CREATE_CATEGORY' | translate }}</mat-label>
          <input matInput formControlName="category" [placeholder]="'AI_STUDIO.CREATE_PLACEHOLDER_CATEGORY' | translate" />
        </mat-form-field>
        <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
          <mat-label>{{ 'AI_STUDIO.CREATE_DESCRIPTION' | translate }}</mat-label>
          <textarea matInput formControlName="description" rows="3"></textarea>
        </mat-form-field>
      </form>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-stroked-button mat-dialog-close style="color: var(--text-muted);">{{ 'COMMON.CANCEL' | translate }}</button>
      <button mat-flat-button color="primary" [disabled]="saving() || form.invalid" (click)="save()">
        {{ saving() ? ('AI_STUDIO.CREATE_CREATING' | translate) : ('AI_STUDIO.CREATE_BTN' | translate) }}
      </button>
    </mat-dialog-actions>
  `,
})
export class DatasetCreateDialogComponent {
  private fb = inject(FormBuilder);
  private studioService = inject(AIStudioService);
  private dialogRef = inject(MatDialogRef<DatasetCreateDialogComponent>);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  saving = signal(false);

  form = this.fb.nonNullable.group({
    name: ['', Validators.required],
    category: [''],
    description: [''],
  });

  save(): void {
    this.saving.set(true);
    this.studioService.createDataset(this.form.getRawValue()).subscribe({
      next: () => { this.toastr.success(this.translate.instant('TOAST.DATASET_CREATED'), this.translate.instant('TOAST.SUCCESS')); this.dialogRef.close(true); },
      error: (err) => { this.saving.set(false); this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR')); },
    });
  }
}
