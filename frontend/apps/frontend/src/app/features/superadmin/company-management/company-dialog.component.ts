import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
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
    MatButtonToggleModule,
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

          <div formGroupName="features" class="mt-4 flex flex-col gap-2">
            <p class="text-sm font-medium m-0">
              {{ 'COMPANY_MGMT.FEATURE_OVERRIDES_TITLE' | translate }}
            </p>
            <p class="text-xs opacity-70 m-0">
              {{ 'COMPANY_MGMT.FEATURE_OVERRIDES_HINT' | translate }}
            </p>
            @for (f of overridableFeatures; track f.key) {
              <div class="flex items-center justify-between gap-3">
                <span class="text-sm">{{ f.labelKey | translate }}</span>
                <mat-button-toggle-group [formControlName]="f.key" hideSingleSelectionIndicator>
                  <mat-button-toggle value="inherit">
                    {{ 'COMPANY_MGMT.FEATURE_INHERIT' | translate }}
                  </mat-button-toggle>
                  <mat-button-toggle value="on">
                    {{ 'COMPANY_MGMT.FEATURE_ON' | translate }}
                  </mat-button-toggle>
                  <mat-button-toggle value="off">
                    {{ 'COMPANY_MGMT.FEATURE_OFF' | translate }}
                  </mat-button-toggle>
                </mat-button-toggle-group>
              </div>
            }
          </div>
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

  /** Per-tenant boolean feature toggles — must mirror the backend
   * ``OVERRIDABLE_FEATURE_KEYS`` whitelist in ``system_features.py``. */
  readonly overridableFeatures = [
    { key: 'client_bbox_overlay', labelKey: 'COMPANY_MGMT.FEATURE_CLIENT_BBOX_OVERLAY' },
    { key: 'data_integration', labelKey: 'COMPANY_MGMT.FEATURE_DATA_INTEGRATION' },
    { key: 'integration_s3_media', labelKey: 'COMPANY_MGMT.FEATURE_INTEGRATION_S3_MEDIA' },
    { key: 'sso_login', labelKey: 'COMPANY_MGMT.FEATURE_SSO_LOGIN' },
  ] as const;

  form = this.fb.nonNullable.group({
    name: [this.data?.name ?? '', Validators.required],
    slug: [this.data?.slug ?? '', [Validators.required, Validators.pattern(/^[a-z0-9-]+$/)]],
    description: [this.data?.description ?? ''],
    is_active: [this.data?.is_active ?? true],
    features: this.fb.nonNullable.group({
      client_bbox_overlay: [this.featureState('client_bbox_overlay')],
      data_integration: [this.featureState('data_integration')],
      integration_s3_media: [this.featureState('integration_s3_media')],
      sso_login: [this.featureState('sso_login')],
    }),
  });

  /** Map the stored override (present=on/off, absent=inherit) to a tri-state. */
  private featureState(key: string): 'inherit' | 'on' | 'off' {
    const overrides = this.data?.feature_overrides;
    if (!overrides || !(key in overrides)) return 'inherit';
    return overrides[key] ? 'on' : 'off';
  }

  /** Collapse the tri-state controls back to a sparse override map (omit
   * "inherit"); returns ``null`` when nothing is overridden so the column is
   * cleared. */
  private buildFeatureOverrides(): Record<string, boolean> | null {
    const features = this.form.getRawValue().features;
    const out: Record<string, boolean> = {};
    for (const { key } of this.overridableFeatures) {
      const state = features[key as keyof typeof features];
      if (state === 'on') out[key] = true;
      else if (state === 'off') out[key] = false;
    }
    return Object.keys(out).length ? out : null;
  }

  save(): void {
    if (this.form.invalid) return;
    this.saving.set(true);
    const raw = this.form.getRawValue();
    const obs = this.data
      ? this.companyService.update(this.data.id, {
          name: raw.name,
          description: raw.description,
          is_active: raw.is_active,
          feature_overrides: this.buildFeatureOverrides(),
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
