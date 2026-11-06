import { Component, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatSelectModule } from '@angular/material/select';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { SettingsSectionHeaderComponent } from '@app/shared/components/settings-section-header/settings-section-header.component';
import { SkeletonLoaderComponent } from '@app/shared/components/skeleton-loader/skeleton-loader.component';
import { ToastrService } from 'ngx-toastr';
import { finalize } from 'rxjs';
import { MatDialog } from '@angular/material/dialog';
import { APP_M3_DIALOG_DEFAULTS } from '@app/core/dialog/app-dialog-defaults';
import { RbacService } from '@app/core/services/rbac.service';
import { TenantCompanyProfileService } from '@app/core/services/tenant-company-profile.service';
import { resolveApiMediaUrl } from '@app/core/utils/api-media-url';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';
import { IVAP_FIELD_WIDTH_FULL } from '@app/shared/components/ivap-form-field/ivap-form-field.constants';
import { ConfirmDialogComponent } from '@app/shared/components/confirm-dialog/confirm-dialog.component';

@Component({
  selector: 'app-company-profile-panel',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    ReactiveFormsModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatButtonModule,
    MatIconModule,
    MatProgressSpinnerModule,
    TranslateModule,
    IvapFormFieldDirective,
    SettingsSectionHeaderComponent,
    SkeletonLoaderComponent,
  ],
  templateUrl: './company-profile-panel.component.html',
})
export class CompanyProfilePanelComponent implements OnInit {
  private fb = inject(FormBuilder);
  readonly profileService = inject(TenantCompanyProfileService);
  private rbac = inject(RbacService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private dialog = inject(MatDialog);

  readonly fieldWidthFull = IVAP_FIELD_WIDTH_FULL;
  readonly canEdit = signal(false);
  readonly saving = signal(false);
  readonly logoUploading = signal(false);

  readonly form: FormGroup = this.fb.nonNullable.group({
    name: ['', Validators.required],
    description: [''],
    legal_name: [''],
    contact_email: ['', Validators.email],
    contact_phone: [''],
    locale: ['th' as 'th' | 'en', Validators.required],
    default_timezone: ['Asia/Bangkok', Validators.required],
  });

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

  ngOnInit(): void {
    this.rbac.ensureLoaded().subscribe(() => {
      this.canEdit.set(this.rbac.hasPermission('settings:write'));
      if (!this.canEdit()) {
        this.form.disable();
      }
    });

    if (!this.profileService.profile()) {
      this.profileService.load().subscribe({
        next: (p) => this.patchForm(p),
        error: (err) => {
          this.toastr.error(
            err.error?.detail || this.translate.instant('SETTINGS.COMPANY_LOAD_FAIL'),
            this.translate.instant('TOAST.ERROR'),
          );
        },
      });
    } else {
      this.patchForm(this.profileService.profile()!);
    }
  }

  isDirty(): boolean {
    return this.form.dirty;
  }

  logoUrl(): string | null {
    return resolveApiMediaUrl(this.profileService.profile()?.logo_url);
  }

  onLogoSelected(event: Event): void {
    if (!this.canEdit()) return;
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    this.logoUploading.set(true);
    this.profileService
      .uploadLogo(file)
      .pipe(finalize(() => this.logoUploading.set(false)))
      .subscribe({
        next: () =>
          this.toastr.success(
            this.translate.instant('SETTINGS.COMPANY_LOGO_SAVED'),
            this.translate.instant('COMPANY.PAGE_TITLE'),
          ),
        error: (err) =>
          this.toastr.error(
            err.error?.detail || this.translate.instant('SETTINGS.COMPANY_LOGO_FAIL'),
            this.translate.instant('TOAST.ERROR'),
          ),
      });
  }

  removeLogo(): void {
    if (!this.canEdit() || !this.profileService.profile()?.logo_url) return;
    this.dialog
      .open(ConfirmDialogComponent, {
        ...APP_M3_DIALOG_DEFAULTS,
        data: {
          title: this.translate.instant('SETTINGS.COMPANY_LOGO_REMOVE_TITLE'),
          message: this.translate.instant('SETTINGS.COMPANY_LOGO_REMOVE_MSG'),
          confirmText: this.translate.instant('SETTINGS.COMPANY_LOGO_REMOVE'),
          color: 'warn',
          icon: 'delete',
        },
      })
      .afterClosed()
      .subscribe((ok) => {
        if (!ok) return;
        this.logoUploading.set(true);
        this.profileService
          .deleteLogo()
          .pipe(finalize(() => this.logoUploading.set(false)))
          .subscribe({
            next: () =>
              this.toastr.success(
                this.translate.instant('SETTINGS.COMPANY_LOGO_REMOVED'),
                this.translate.instant('COMPANY.PAGE_TITLE'),
              ),
            error: (err) =>
              this.toastr.error(
                err.error?.detail || this.translate.instant('SETTINGS.COMPANY_LOGO_FAIL'),
                this.translate.instant('TOAST.ERROR'),
              ),
          });
      });
  }

  discard(): void {
    const profile = this.profileService.profile();
    if (!profile) return;
    this.patchForm(profile);
    this.form.markAsPristine();
  }

  save(): void {
    if (!this.canEdit() || this.form.invalid || !this.form.dirty) return;
    this.saving.set(true);
    const raw = this.form.getRawValue();
    this.profileService
      .update({
        name: raw.name.trim(),
        description: raw.description.trim() || null,
        legal_name: raw.legal_name.trim() || null,
        contact_email: raw.contact_email.trim() || null,
        contact_phone: raw.contact_phone.trim() || null,
        locale: raw.locale,
        default_timezone: raw.default_timezone,
      })
      .pipe(finalize(() => this.saving.set(false)))
      .subscribe({
        next: (p) => {
          this.patchForm(p);
          this.form.markAsPristine();
          this.toastr.success(
            this.translate.instant('SETTINGS.COMPANY_SAVED'),
            this.translate.instant('COMPANY.PAGE_TITLE'),
          );
        },
        error: (err) =>
          this.toastr.error(
            err.error?.detail || this.translate.instant('SETTINGS.COMPANY_SAVE_FAIL'),
            this.translate.instant('TOAST.ERROR'),
          ),
      });
  }

  private patchForm(p: {
    name: string;
    description: string | null;
    legal_name: string | null;
    contact_email: string | null;
    contact_phone: string | null;
    locale: string;
    default_timezone: string;
  }): void {
    this.form.patchValue({
      name: p.name,
      description: p.description ?? '',
      legal_name: p.legal_name ?? '',
      contact_email: p.contact_email ?? '',
      contact_phone: p.contact_phone ?? '',
      locale: (p.locale === 'en' ? 'en' : 'th') as 'th' | 'en',
      default_timezone: p.default_timezone || 'Asia/Bangkok',
    });
  }
}
