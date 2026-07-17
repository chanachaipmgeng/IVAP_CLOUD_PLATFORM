import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { CompanyService } from '@app/core/services/company.service';
import { CompanyCreate, CompanyResponse, CompanyUpdate } from '@app/core/models';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';

const BYTES_PER_GB = 1024 ** 3;

@Component({
  selector: 'app-company-dialog',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    ReactiveFormsModule,
    MatDialogModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatButtonModule,
    MatIconModule,
    MatSlideToggleModule,
    MatButtonToggleModule,
    TranslateModule,
    IvapFormFieldDirective,
  ],
  templateUrl: './company-dialog.component.html',
})
export class CompanyDialogComponent {
  private fb = inject(FormBuilder);
  private dialogRef = inject(MatDialogRef<CompanyDialogComponent>);
  private companyService = inject(CompanyService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  data = inject<CompanyResponse | null>(MAT_DIALOG_DATA);

  saving = signal(false);

  readonly planTierOptions = [
    { value: 'ppe_starter', labelKey: 'COMPANY_MGMT.PLAN_PPE_STARTER' },
    { value: 'standard', labelKey: 'COMPANY_MGMT.PLAN_STANDARD' },
  ] as const;

  readonly localeOptions: { value: 'th' | 'en'; labelKey: string }[] = [
    { value: 'th', labelKey: 'SETTINGS.COMPANY_LOCALE_TH' },
    { value: 'en', labelKey: 'SETTINGS.COMPANY_LOCALE_EN' },
  ];

  readonly timezoneOptions = [
    'Asia/Bangkok',
    'Asia/Singapore',
    'Asia/Tokyo',
    'Asia/Ho_Chi_Minh',
    'UTC',
    'Europe/London',
    'America/New_York',
  ];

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
    plan_tier: [this.data?.plan_tier ?? 'ppe_starter', Validators.required],
    max_cameras: [this.data?.max_cameras ?? 1, [Validators.min(0)]],
    max_pipelines: [this.data?.max_pipelines ?? ('' as number | '')],
    max_concurrent_running_pipelines: [
      this.data?.max_concurrent_running_pipelines ?? 10,
      [Validators.min(1), Validators.max(500)],
    ],
    max_storage_gb: [this.storageGbFromBytes(this.data?.max_storage_bytes)],
    legal_name: [this.data?.legal_name ?? ''],
    contact_email: [this.data?.contact_email ?? '', Validators.email],
    contact_phone: [this.data?.contact_phone ?? ''],
    locale: [((this.data?.locale ?? 'th') as 'th' | 'en'), Validators.required],
    default_timezone: [this.data?.default_timezone ?? 'Asia/Bangkok', Validators.required],
    is_active: [this.data?.is_active ?? true],
    features: this.fb.nonNullable.group({
      client_bbox_overlay: [this.featureState('client_bbox_overlay')],
      data_integration: [this.featureState('data_integration')],
      integration_s3_media: [this.featureState('integration_s3_media')],
      sso_login: [this.featureState('sso_login')],
    }),
  });

  private storageGbFromBytes(bytes: number | null | undefined): number | '' {
    if (bytes == null) return '';
    return Math.round((bytes / BYTES_PER_GB) * 100) / 100;
  }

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

  private optionalInt(value: number | '' | null | undefined): number | null {
    if (value === '' || value == null) return null;
    return Number(value);
  }

  private optionalText(value: string): string | null {
    const t = value.trim();
    return t || null;
  }

  private storageBytesFromGb(value: number | ''): number | null {
    if (value === '' || value == null) return null;
    return Math.round(Number(value) * BYTES_PER_GB);
  }

  private sharedPayload() {
    const raw = this.form.getRawValue();
    return {
      name: raw.name.trim(),
      description: this.optionalText(raw.description),
      plan_tier: raw.plan_tier,
      max_cameras: this.optionalInt(raw.max_cameras),
      max_pipelines: this.optionalInt(raw.max_pipelines),
      max_concurrent_running_pipelines: this.optionalInt(raw.max_concurrent_running_pipelines),
      max_storage_bytes: this.storageBytesFromGb(raw.max_storage_gb),
      legal_name: this.optionalText(raw.legal_name),
      contact_email: this.optionalText(raw.contact_email),
      contact_phone: this.optionalText(raw.contact_phone),
      locale: raw.locale,
      default_timezone: raw.default_timezone.trim(),
    };
  }

  private buildCreatePayload(): CompanyCreate {
    const shared = this.sharedPayload();
    return {
      ...shared,
      slug: this.form.getRawValue().slug.trim(),
    };
  }

  private buildUpdatePayload(): CompanyUpdate {
    return {
      ...this.sharedPayload(),
      is_active: this.form.getRawValue().is_active,
      feature_overrides: this.buildFeatureOverrides(),
    };
  }

  save(): void {
    if (this.form.invalid) return;
    this.saving.set(true);
    const obs = this.data
      ? this.companyService.update(this.data.id, this.buildUpdatePayload())
      : this.companyService.create(this.buildCreatePayload());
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
