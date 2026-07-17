import { Component, computed, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatButtonModule } from '@angular/material/button';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ToastrService } from 'ngx-toastr';
import { EnterpriseService } from '@app/core/services/enterprise.service';
import { SsoProviderResponse } from '@app/core/models';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';
import {
  patchSsoFormFromProvider,
  ssoConfigFromForm,
} from '@app/core/utils/sso-provider-config.util';

export interface SsoProviderDialogData {
  provider: SsoProviderResponse | null;
}

@Component({
  selector: 'app-sso-provider-dialog',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    ReactiveFormsModule,
    MatDialogModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatButtonModule,
    MatSlideToggleModule,
    TranslateModule,
    IvapFormFieldDirective,
  ],
  template: `
    <h2 mat-dialog-title>
      {{ editing() ? ('ENTERPRISE.SSO_EDIT' | translate) : ('ENTERPRISE.SSO_ADD' | translate) }}
    </h2>
    <mat-dialog-content class="!min-w-[min(100vw-2rem,560px)] !max-w-[560px]">
      <form [formGroup]="form" class="grid grid-cols-1 sm:grid-cols-2 gap-3 mt-2">
        <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="sm:col-span-2">
          <mat-label>{{ 'ENTERPRISE.SSO_NAME' | translate }}</mat-label>
          <input matInput formControlName="name" />
        </mat-form-field>
        <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic">
          <mat-label>{{ 'ENTERPRISE.SSO_TYPE' | translate }}</mat-label>
          <mat-select formControlName="provider_type">
            <mat-option value="oidc">OIDC</mat-option>
            <mat-option value="saml">SAML</mat-option>
          </mat-select>
        </mat-form-field>
        <div class="flex items-center px-1">
          <mat-slide-toggle formControlName="is_active">{{ 'ENTERPRISE.SSO_ACTIVE' | translate }}</mat-slide-toggle>
        </div>
        <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="sm:col-span-2">
          <mat-label>{{ 'ENTERPRISE.SSO_ISSUER' | translate }}</mat-label>
          <input matInput formControlName="issuer_url" placeholder="https://idp.example.com" />
        </mat-form-field>
        <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic">
          <mat-label>{{ 'ENTERPRISE.SSO_CLIENT_ID' | translate }}</mat-label>
          <input matInput formControlName="client_id" />
        </mat-form-field>
        <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic">
          <mat-label>{{ 'ENTERPRISE.SSO_CLIENT_SECRET' | translate }}</mat-label>
          <input matInput type="password" formControlName="client_secret" autocomplete="new-password" />
          @if (editing()) {
            <mat-hint>{{ 'ENTERPRISE.SSO_SECRET_KEEP_HINT' | translate }}</mat-hint>
          }
        </mat-form-field>
        <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="sm:col-span-2">
          <mat-label>{{ 'ENTERPRISE.SSO_EMAIL_DOMAINS' | translate }}</mat-label>
          <input matInput formControlName="email_domains" placeholder="example.com, corp.example.com" />
          <mat-hint>{{ 'ENTERPRISE.SSO_EMAIL_DOMAINS_HINT' | translate }}</mat-hint>
        </mat-form-field>
      </form>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-stroked-button mat-dialog-close>{{ 'COMMON.CANCEL' | translate }}</button>
      <button mat-flat-button color="primary" (click)="save()" [disabled]="form.invalid || saving()">
        {{ saving() ? ('COMMON.LOADING' | translate) : ('COMMON.SAVE' | translate) }}
      </button>
    </mat-dialog-actions>
  `,
})
export class SsoProviderDialogComponent {
  private fb = inject(FormBuilder);
  private dialogRef = inject(MatDialogRef<SsoProviderDialogComponent>);
  private enterprise = inject(EnterpriseService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  data = inject<SsoProviderDialogData>(MAT_DIALOG_DATA);

  saving = signal(false);
  editing = computed(() => !!this.data.provider);

  form = this.fb.nonNullable.group({
    name: ['', Validators.required],
    provider_type: ['oidc' as 'oidc' | 'saml', Validators.required],
    issuer_url: [''],
    client_id: ['', Validators.required],
    client_secret: [''],
    email_domains: [''],
    is_active: [false],
  });

  constructor() {
    const patch = patchSsoFormFromProvider(this.data.provider);
    this.form.patchValue(patch);
    if (this.data.provider) {
      this.form.controls.client_secret.clearValidators();
    } else {
      this.form.controls.client_secret.setValidators([Validators.required]);
    }
    this.form.controls.client_secret.updateValueAndValidity();
  }

  save(): void {
    if (this.form.invalid) return;
    this.saving.set(true);
    const raw = this.form.getRawValue();
    const config = ssoConfigFromForm(raw, this.data.provider?.config);

    const obs = this.data.provider
      ? this.enterprise.updateSsoProvider(this.data.provider.id, {
          name: raw.name.trim(),
          provider_type: raw.provider_type,
          is_active: raw.is_active,
          config,
        })
      : this.enterprise.createSsoProvider({
          name: raw.name.trim(),
          provider_type: raw.provider_type,
          is_active: raw.is_active,
          config,
        });

    obs.subscribe({
      next: () => {
        this.toastr.success(
          this.translate.instant(this.editing() ? 'ENTERPRISE.SSO_UPDATED' : 'ENTERPRISE.SSO_ADDED'),
        );
        this.dialogRef.close(true);
      },
      error: (err) => {
        this.saving.set(false);
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'));
      },
    });
  }
}
