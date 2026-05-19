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

@Component({
  selector: 'app-company-dialog',
  standalone: true,
  imports: [ReactiveFormsModule, MatDialogModule, MatFormFieldModule, MatInputModule, MatButtonModule, MatIconModule, MatSlideToggleModule],
  template: `
    <h2 mat-dialog-title style="color: var(--text-primary);">{{ data ? 'Edit Company' : 'New Company' }}</h2>
    <mat-dialog-content>
      <form [formGroup]="form" class="flex flex-col gap-4 mt-2">
        <label class="block text-xs font-semibold uppercase tracking-wider" style="color: var(--text-secondary);">Company Name</label>
        <mat-form-field appearance="outline"><input matInput formControlName="name" placeholder="Acme Corp"></mat-form-field>

        <label class="block text-xs font-semibold uppercase tracking-wider" style="color: var(--text-secondary);">Slug</label>
        <mat-form-field appearance="outline"><input matInput formControlName="slug" placeholder="acme-corp" [readonly]="!!data"></mat-form-field>

        <label class="block text-xs font-semibold uppercase tracking-wider" style="color: var(--text-secondary);">Description</label>
        <mat-form-field appearance="outline"><textarea matInput formControlName="description" rows="3"></textarea></mat-form-field>

        @if (data) {
          <mat-slide-toggle formControlName="is_active">Active</mat-slide-toggle>
        }
      </form>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-button mat-dialog-close style="color: var(--text-muted);">Cancel</button>
      <button mat-flat-button (click)="save()" [disabled]="form.invalid || saving()" class="!rounded-xl"
              style="background: linear-gradient(135deg, var(--accent-purple), var(--accent-blue)) !important; color: white !important;">
        {{ saving() ? 'Saving...' : 'Save' }}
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
  data: CompanyResponse | null = inject(MAT_DIALOG_DATA);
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
      ? this.companyService.update(this.data.id, { name: raw.name, description: raw.description, is_active: raw.is_active })
      : this.companyService.create({ name: raw.name, slug: raw.slug, description: raw.description });

    obs.subscribe({
      next: (result) => { this.toastr.success(this.translate.instant('TOAST.SUCCESS'), this.translate.instant('TOAST.SUCCESS')); this.dialogRef.close(result); },
      error: (err) => { this.saving.set(false); this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR')); },
    });
  }
}
