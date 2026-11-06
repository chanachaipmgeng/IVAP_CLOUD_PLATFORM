import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { DomSanitizer, SafeHtml } from '@angular/platform-browser';
import { ToastrService } from 'ngx-toastr';
import { of, switchMap } from 'rxjs';
import { AuthService } from '@app/core/services/auth.service';
import { TokenService } from '@app/core/services/token.service';
import { UserService } from '@app/core/services/user.service';
import { MfaSetupResponse, UserEmployeeProfile, UserResponse } from '@app/core/models';
import { AuthFieldComponent } from '@app/shared/components/auth-field/auth-field.component';
import { PasswordStrengthMeterComponent } from '@app/shared/components/password-strength-meter/password-strength-meter.component';
import { PageHeaderComponent } from '@app/shared/components/page-header/page-header.component';
import { SkeletonLoaderComponent } from '@app/shared/components/skeleton-loader/skeleton-loader.component';
import { CanComponentDeactivate } from '@app/core/guards/unsaved-changes.guard';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';
import { userAvatarUrl, userInitials } from '@app/core/utils/user-avatar-url';

@Component({
  selector: 'app-profile',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    ReactiveFormsModule,
    TranslateModule,
    MatButtonModule,
    MatIconModule,
    MatFormFieldModule,
    MatInputModule,
    AuthFieldComponent,
    PasswordStrengthMeterComponent,
    SkeletonLoaderComponent,
    IvapFormFieldDirective,
    PageHeaderComponent,
  ],
  templateUrl: './profile.component.html',
  // The QR arrives as inline <svg> from the API with its own width/height;
  // cap it so a narrow phone viewport cannot overflow the card.
  styles: [':host ::ng-deep .ivap-mfa-qr svg { max-width: 100%; height: auto; }'],
})
export class ProfileComponent implements OnInit, CanComponentDeactivate {
  private fb = inject(FormBuilder);
  private authService = inject(AuthService);
  private userService = inject(UserService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private sanitizer = inject(DomSanitizer);
  private tokenService = inject(TokenService);

  currentUser = signal<UserResponse | null>(null);
  loading = signal(false);
  profileSaving = signal(false);
  avatarPreviewUrl = signal<string | null>(null);
  pendingAvatarFile = signal<File | null>(null);
  removeExistingAvatar = signal(false);

  existingAvatarUrl = computed(() => {
    if (this.removeExistingAvatar()) return null;
    return userAvatarUrl(this.currentUser());
  });

  initials = computed(() => userInitials(this.profileForm.controls.full_name.value));

  profileForm = this.fb.nonNullable.group({
    full_name: ['', Validators.required],
    employee_profile: this.fb.group({
      employee_id: [''],
      phone: [''],
      department: [''],
      job_title: [''],
      notes: [''],
    }),
  });

  passwordForm = this.fb.nonNullable.group({
    oldPassword: ['', Validators.required],
    newPassword: ['', [Validators.required, Validators.minLength(8)]],
    confirmPassword: ['', Validators.required],
  });

  // ── MFA (TOTP) ──
  mfaBusy = signal(false);
  mfaSetup = signal<MfaSetupResponse | null>(null);
  /** Policy demands TOTP from this account (JWT `mfa_pending`) — the rest of
   * the app is locked until enrollment completes. */
  mfaEnrollmentRequired = signal(false);
  /** The API renders the QR itself; the markup is a plain <svg> with no script
   * or event handlers, so trusting it is limited to what our own API emits. */
  mfaQr = computed<SafeHtml | null>(() => {
    const svg = this.mfaSetup()?.qr_svg;
    return svg ? this.sanitizer.bypassSecurityTrustHtml(svg) : null;
  });
  mfaForm = this.fb.nonNullable.group({
    code: ['', [Validators.required, Validators.minLength(6), Validators.maxLength(8)]],
  });

  ngOnInit(): void {
    // Read the gate straight from the access token: the tenant nav merges query
    // params, so a ?mfa=setup marker would stick to every later URL.
    this.mfaEnrollmentRequired.set(this.tokenService.isMfaEnrollmentPending());
    this.authService.getMe().subscribe({
      next: (user) => {
        this.applyUser(user);
        if (this.mfaEnrollmentRequired() && !user.mfa_enabled) this.startMfaSetup();
      },
      error: () => this.toastr.error(this.translate.instant('PROFILE.LOAD_FAIL')),
    });
  }

  canDeactivate(): boolean {
    const avatarDirty = !!this.pendingAvatarFile() || this.removeExistingAvatar();
    return !this.passwordForm.dirty && !this.profileForm.dirty && !avatarDirty;
  }

  onAvatarSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) return;
    this.revokePreview();
    this.pendingAvatarFile.set(file);
    this.avatarPreviewUrl.set(URL.createObjectURL(file));
    this.removeExistingAvatar.set(false);
    input.value = '';
  }

  clearAvatarSelection(): void {
    this.revokePreview();
    this.pendingAvatarFile.set(null);
    if (this.currentUser()?.avatar_url) {
      this.removeExistingAvatar.set(true);
    }
  }

  onSaveProfile(): void {
    if (this.profileForm.invalid) {
      this.profileForm.markAllAsTouched();
      return;
    }
    const user = this.currentUser();
    if (!user) return;

    this.profileSaving.set(true);
    const raw = this.profileForm.getRawValue();
    const full_name = raw.full_name.trim();
    const employee_profile = this.employeePayload();

    this.userService
      .updateMe({ full_name, employee_profile })
      .pipe(switchMap((updated) => this.applyAvatar(updated)))
      .subscribe({
        next: (updated) => {
          this.profileSaving.set(false);
          if (updated) this.applyUser(updated);
          this.toastr.success(this.translate.instant('PROFILE.PROFILE_SAVED'));
        },
        error: (err) => {
          this.profileSaving.set(false);
          const msg = err.error?.detail || this.translate.instant('PROFILE.PROFILE_SAVE_FAIL');
          this.toastr.error(msg, this.translate.instant('COMMON.ERROR'));
        },
      });
  }

  onChangePassword(): void {
    if (this.passwordForm.invalid) {
      this.passwordForm.markAllAsTouched();
      return;
    }

    const { oldPassword, newPassword, confirmPassword } = this.passwordForm.getRawValue();

    if (newPassword !== confirmPassword) {
      this.toastr.error(this.translate.instant('PROFILE.PASSWORD_MISMATCH'), this.translate.instant('COMMON.ERROR'));
      return;
    }

    this.loading.set(true);
    this.authService.changePassword({ old_password: oldPassword, new_password: newPassword }).subscribe({
      next: () => {
        this.loading.set(false);
        this.toastr.success(this.translate.instant('PROFILE.PASSWORD_CHANGED'));
        this.passwordForm.reset();
      },
      error: (err) => {
        this.loading.set(false);
        const msg = err.error?.detail || err.error?.message || this.translate.instant('PROFILE.PASSWORD_CHANGE_FAIL');
        this.toastr.error(msg, this.translate.instant('COMMON.ERROR'));
      },
    });
  }

  startMfaSetup(): void {
    this.mfaBusy.set(true);
    this.authService.mfaSetup().subscribe({
      next: (res) => {
        this.mfaBusy.set(false);
        this.mfaSetup.set(res);
        this.mfaForm.reset();
      },
      error: (err) => {
        this.mfaBusy.set(false);
        this.toastr.error(err.error?.detail || this.translate.instant('COMMON.ERROR'));
      },
    });
  }

  cancelMfaSetup(): void {
    this.mfaSetup.set(null);
    this.mfaForm.reset();
  }

  confirmMfaEnable(): void {
    if (this.mfaForm.invalid) {
      this.mfaForm.markAllAsTouched();
      return;
    }
    this.mfaBusy.set(true);
    this.authService.mfaEnable(this.mfaForm.getRawValue().code.trim()).subscribe({
      next: (user) => {
        this.mfaBusy.set(false);
        this.mfaSetup.set(null);
        this.mfaForm.reset();
        this.currentUser.set(user);
        this.toastr.success(this.translate.instant('PROFILE.MFA_ENABLED_OK'));

        // The current token still carries `mfa_pending`; trade it for a clean
        // one so the user is not left staring at a locked app after enrolling.
        if (this.mfaEnrollmentRequired()) {
          this.authService.refreshAccessToken().subscribe({
            next: () => this.mfaEnrollmentRequired.set(false),
            error: () => this.authService.logout(),
          });
        }
      },
      error: (err) => {
        this.mfaBusy.set(false);
        this.toastr.error(
          err.error?.detail || this.translate.instant('PROFILE.MFA_CODE_INVALID'),
          this.translate.instant('COMMON.ERROR'),
        );
      },
    });
  }

  disableMfa(): void {
    if (this.mfaForm.invalid) {
      this.mfaForm.markAllAsTouched();
      return;
    }
    this.mfaBusy.set(true);
    this.authService.mfaDisable(this.mfaForm.getRawValue().code.trim()).subscribe({
      next: (user) => {
        this.mfaBusy.set(false);
        this.mfaForm.reset();
        this.currentUser.set(user);
        this.toastr.success(this.translate.instant('PROFILE.MFA_DISABLED_OK'));
      },
      error: (err) => {
        this.mfaBusy.set(false);
        this.toastr.error(
          err.error?.detail || this.translate.instant('PROFILE.MFA_CODE_INVALID'),
          this.translate.instant('COMMON.ERROR'),
        );
      },
    });
  }

  copyMfaSecret(): void {
    const secret = this.mfaSetup()?.secret;
    if (!secret) return;
    void navigator.clipboard?.writeText(secret).then(() => {
      this.toastr.success(this.translate.instant('PROFILE.MFA_SECRET_COPIED'));
    });
  }

  private applyUser(user: UserResponse): void {
    this.currentUser.set(user);
    this.profileForm.patchValue({
      full_name: user.full_name ?? '',
      employee_profile: {
        employee_id: user.employee_id ?? '',
        phone: user.phone ?? '',
        department: user.department ?? '',
        job_title: user.job_title ?? '',
        notes: user.notes ?? '',
      },
    });
    this.revokePreview();
    this.pendingAvatarFile.set(null);
    this.removeExistingAvatar.set(false);
    this.profileForm.markAsPristine();
  }

  private employeePayload(): UserEmployeeProfile {
    const ep = this.profileForm.controls.employee_profile.getRawValue();
    return {
      employee_id: (ep.employee_id ?? '').trim() || null,
      phone: (ep.phone ?? '').trim() || null,
      department: (ep.department ?? '').trim() || null,
      job_title: (ep.job_title ?? '').trim() || null,
      notes: (ep.notes ?? '').trim() || null,
    };
  }

  private applyAvatar(user: UserResponse) {
    const file = this.pendingAvatarFile();
    if (file) {
      return this.userService.uploadMyAvatar(file);
    }
    if (this.removeExistingAvatar()) {
      return this.userService.deleteMyAvatar();
    }
    return of(user);
  }

  private revokePreview(): void {
    const url = this.avatarPreviewUrl();
    if (url) URL.revokeObjectURL(url);
    this.avatarPreviewUrl.set(null);
  }
}
