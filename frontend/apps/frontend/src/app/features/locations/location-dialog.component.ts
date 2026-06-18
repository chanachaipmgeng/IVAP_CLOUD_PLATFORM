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
import { switchMap, of } from 'rxjs';
import { LocationService } from '../../core/services/location.service';
import { TokenService } from '../../core/services/token.service';
import { LocationResponse } from '../../core/models';
import { IvapFormFieldDirective } from '../../shared/components/ivap-form-field/ivap-form-field.directive';

@Component({
  selector: 'app-location-dialog',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [ReactiveFormsModule, MatDialogModule, MatFormFieldModule, MatInputModule, MatButtonModule, MatIconModule, MatSlideToggleModule, TranslateModule, IvapFormFieldDirective],
  template: `
    <h2 mat-dialog-title class="text-primary">
      {{ data ? ('COMMON.EDIT' | translate) : ('COMMON.ADD' | translate) }} {{ 'LOCATIONS.TITLE' | translate }}
    </h2>
    <mat-dialog-content>
      <form [formGroup]="form" class="flex flex-col gap-2 mt-2">
        <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline" class="w-full">
          <mat-label>{{ 'LOCATIONS.FIELD_NAME' | translate }}</mat-label>
          <input matInput formControlName="name" [placeholder]="'LOCATIONS.NAME_PLACEHOLDER' | translate" />
        </mat-form-field>
        <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline" class="w-full">
          <mat-label>{{ 'LOCATIONS.FIELD_ADDRESS' | translate }}</mat-label>
          <textarea matInput formControlName="address" rows="2"></textarea>
        </mat-form-field>
        @if (data) {
          <mat-slide-toggle formControlName="is_active" class="mt-1">
            {{ 'LOCATIONS.FIELD_ACTIVE' | translate }}
          </mat-slide-toggle>
        }
        <!-- Floor plan upload -->
        <div class="mt-1">
          <p class="text-xs mb-2" style="color: var(--text-secondary);">{{ 'LOCATIONS.FLOOR_PLAN_LABEL' | translate }}</p>
          <div class="flex items-center gap-3">
            <button mat-stroked-button type="button" (click)="fileInput.click()">
              <mat-icon>upload_file</mat-icon>
              {{ 'LOCATIONS.FLOOR_PLAN_BTN' | translate }}
            </button>
            @if (floorPlanFile()) {
              <span class="text-xs text-muted truncate max-w-[200px]">{{ floorPlanFile()!.name }}</span>
              <button mat-icon-button type="button" (click)="clearFloorPlan()" [attr.aria-label]="'COMMON.CLEAR' | translate">
                <mat-icon class="!text-base">close</mat-icon>
              </button>
            } @else if (data?.map_image_url) {
              <span class="text-xs" style="color: var(--accent-cyan);">{{ 'LOCATIONS.FLOOR_PLAN_EXISTS' | translate }}</span>
            }
          </div>
          <input #fileInput type="file" accept="image/*" class="hidden" (change)="onFileSelected($event)" />
        </div>
      </form>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-stroked-button mat-dialog-close type="button" class="text-muted">{{ 'COMMON.CANCEL' | translate }}</button>
      <button
        mat-flat-button
        color="primary"
        type="button"
        (click)="save()"
        [disabled]="form.invalid || saving()"
      >
        {{ saving() ? ('COMMON.LOADING' | translate) : ('COMMON.SAVE' | translate) }}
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
  private translate = inject(TranslateService);
  data: LocationResponse | null = inject(MAT_DIALOG_DATA);
  saving = signal(false);
  floorPlanFile = signal<File | null>(null);

  form = this.fb.nonNullable.group({
    name: [this.data?.name ?? '', Validators.required],
    address: [this.data?.address ?? ''],
    is_active: [this.data?.is_active ?? true],
  });

  onFileSelected(event: Event): void {
    const file = (event.target as HTMLInputElement).files?.[0];
    if (file) this.floorPlanFile.set(file);
  }

  clearFloorPlan(): void {
    this.floorPlanFile.set(null);
  }

  save(): void {
    if (this.form.invalid) return;
    this.saving.set(true);
    const raw = this.form.getRawValue();
    const companyId = this.data?.company_id ?? this.tokenService.getCompanyId() ?? '';
    const file = this.floorPlanFile();

    const locationObs = this.data
      ? this.locationService.update(this.data.id, {
          name: raw.name,
          address: raw.address,
          is_active: raw.is_active,
        })
      : this.locationService.create({ name: raw.name, address: raw.address, company_id: companyId });

    locationObs.pipe(
      switchMap((loc) => file ? this.locationService.uploadFloorPlan(loc.id, file, loc.company_id ?? companyId) : of(loc)),
    ).subscribe({
      next: (result) => {
        this.toastr.success(this.translate.instant('TOAST.LOCATION_SAVED'), this.translate.instant('TOAST.SUCCESS'));
        this.dialogRef.close(result);
      },
      error: (err) => {
        this.saving.set(false);
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR'));
      },
    });
  }
}
