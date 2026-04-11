import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { ToastrService } from 'ngx-toastr';
import { LocationService } from '../../core/services/location.service';
import { TokenService } from '../../core/services/token.service';
import { LocationResponse } from '../../core/models';

@Component({
  selector: 'app-location-dialog',
  standalone: true,
  imports: [ReactiveFormsModule, MatDialogModule, MatFormFieldModule, MatInputModule, MatButtonModule, MatIconModule],
  template: `
    <h2 mat-dialog-title style="color: var(--text-primary);">{{ data ? 'Edit Location' : 'Add Location' }}</h2>
    <mat-dialog-content>
      <form [formGroup]="form" class="flex flex-col gap-4 mt-2">
        <label class="block text-xs font-semibold uppercase tracking-wider" style="color: var(--text-secondary);">Name</label>
        <mat-form-field appearance="outline"><input matInput formControlName="name" placeholder="Building A"></mat-form-field>
        <label class="block text-xs font-semibold uppercase tracking-wider" style="color: var(--text-secondary);">Address</label>
        <mat-form-field appearance="outline"><textarea matInput formControlName="address" rows="2"></textarea></mat-form-field>
      </form>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-button mat-dialog-close style="color: var(--text-muted);">Cancel</button>
      <button mat-flat-button (click)="save()" [disabled]="form.invalid || saving()" class="!rounded-xl"
              style="background: linear-gradient(135deg, var(--accent-cyan), var(--accent-blue)) !important; color: white !important;">
        {{ saving() ? 'Saving...' : 'Save' }}
      </button>
    </mat-dialog-actions>
  `,
})
export class LocationDialogComponent {
  private fb = inject(FormBuilder);
  private dialogRef = inject(MatDialogRef<LocationDialogComponent>);
  private locationService = inject(LocationService);
  private tokenService = inject(TokenService);
  private toastr = inject(ToastrService);
  data: LocationResponse | null = inject(MAT_DIALOG_DATA);
  saving = signal(false);

  form = this.fb.nonNullable.group({
    name: [this.data?.name ?? '', Validators.required],
    address: [this.data?.address ?? ''],
  });

  save(): void {
    if (this.form.invalid) return;
    this.saving.set(true);
    const raw = this.form.getRawValue();
    const companyId = this.data?.company_id ?? this.tokenService.getCompanyId() ?? '';

    const obs = this.data
      ? this.locationService.update(this.data.id, { name: raw.name, address: raw.address })
      : this.locationService.create({ name: raw.name, address: raw.address, company_id: companyId });

    obs.subscribe({
      next: (result) => { this.toastr.success('Location saved', 'Success'); this.dialogRef.close(result); },
      error: (err) => { this.saving.set(false); this.toastr.error(err.error?.detail || 'Failed', 'Error'); },
    });
  }
}
