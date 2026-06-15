import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { CompanyService } from '../../../core/services/company.service';
import { CompanyResponse } from '../../../core/models';
import { IvapFormFieldDirective } from '../../../shared/components/ivap-form-field/ivap-form-field.directive';

@Component({
  selector: 'app-company-dialog',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    ReactiveFormsModule,
    MatDialogModule,
    MatFormFieldModule,
    MatInputModule,
    MatButtonModule,
    MatIconModule,
    MatSlideToggleModule,
    TranslateModule,
    IvapFormFieldDirective,
  ],
  template: `
    <h2 mat-dialog-title>
      {{ (data ? 'COMPANY_MGMT.DIALOG_EDIT_TITLE' : 'COMPANY_MGMT.DIALOG_NEW_TITLE') | translate }}
    </h2>
    <mat-dialog-content>
      <form [formGroup]="form" class="flex flex-col gap-1 mt-2">
        <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
          <mat-label>{{ 'COMPANY_MGMT.FIELD_NAME' | translate }}</mat-label>
          <input matInput formControlName="name" [placeholder]="'COMPANY_MGMT.PLACEHOLDER_NAME' | translate" />
        </mat-form-field>

        <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
          <mat-label>{{ 'COMPANY_MGMT.FIELD_SLUG' | translate }}</mat-label>
          <input
            matInput
            formControlName="slug"
            [placeholder]="'COMPANY_MGMT.PLACEHOLDER_SLUG' | translate"
            [readonly]="!!data"
          />
        </mat-form-field>

        <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
          <mat-label>{{ 'COMPANY_MGMT.FIELD_DESCRIPTION' | translate }}</mat-label>
          <textarea matInput formControlName="description" rows="3"></textarea>
        </mat-form-field>

        @if (data) {
          <mat-slide-toggle formControlName="is_active" color="primary">
            {{ 'COMMON.ACTIVE' | translate }}
          </mat-slide-toggle>
        }
      </form>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-stroked-button mat-dialog-close>{{ 'COMMON.CANCEL' | translate }}</button>
      <button mat-flat-button color="primary" (click)="save()" [disabled]="form.invalid || saving()">
        {{ saving() ? ('COMPANY_MGMT.SAVING' | translate) : ('COMMON.SAVE' | translate) }}
      </button>
    </mat-dialog-actions>
  `,
})
export class CompanyDialogComponent {
  private fb = inject(FormBuilder);
  private dialogRef = inject(MatDialogRef<CompanyDialogComponent>);
  private companyService = inject(CompanyService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  data = inject<CompanyResponse | null>(MAT_DIALOG_DATA);

  saving = signal(false);

  form = this.fb.nonNullable.group({
    name: [this.data?.name ?? '', Validators.required],
    slug: [this.data?.slug ?? '', [Validators.required, Validators.pattern(/^[a-z0-9-]+$/)]],
    description: [this.data?.description ?? ''],
    is_active: [this.data?.is_active ?? true],
  });

  save(): void {
    if (this.form.invalid) return;
    this.saving.set(true);
    const raw = this.form.getRawValue();
    const obs = this.data
      ? this.companyService.update(this.data.id, {
          name: raw.name,
          description: raw.description,
          is_active: raw.is_active,
        })
      : this.companyService.create({
          name: raw.name,
          slug: raw.slug,
          description: raw.description,
        });
    obs.subscribe({
      next: (result) => {
        this.toastr.success(this.translate.instant('TOAST.SUCCESS'), this.translate.instant('TOAST.SUCCESS'));
        this.dialogRef.close(result);
      },
      error: (err) => {
        this.saving.set(false);
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR'));
      },
    });
  }
}
