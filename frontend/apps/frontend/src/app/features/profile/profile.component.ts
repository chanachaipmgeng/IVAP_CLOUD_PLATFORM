import { Component, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { ToastrService } from 'ngx-toastr';
import { AuthService } from '../../core/services/auth.service';
import { UserService } from '../../core/services/user.service';
import { UserResponse } from '../../core/models';
import { AuthFieldComponent } from '../auth/auth-field.component';
import { PasswordStrengthMeterComponent } from '../../shared/components/password-strength-meter/password-strength-meter.component';
import { PageHeaderComponent } from '../../shared/components/page-header/page-header.component';
import { SkeletonLoaderComponent } from '../../shared/components/skeleton-loader/skeleton-loader.component';
import { UnsavedChangesGuard, CanComponentDeactivate } from '../../core/guards/unsaved-changes.guard';
import { IvapFormFieldDirective } from '../../shared/components/ivap-form-field/ivap-form-field.directive';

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
})
export class ProfileComponent implements OnInit, CanComponentDeactivate {
  private fb = inject(FormBuilder);
  private authService = inject(AuthService);
  private userService = inject(UserService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  currentUser = signal<UserResponse | null>(null);
  loading = signal(false);
  profileSaving = signal(false);

  profileForm = this.fb.nonNullable.group({
    full_name: ['', Validators.required],
  });

  passwordForm = this.fb.nonNullable.group({
    oldPassword: ['', Validators.required],
    newPassword: ['', [Validators.required, Validators.minLength(8)]],
    confirmPassword: ['', Validators.required],
  });

  ngOnInit(): void {
    this.authService.getMe().subscribe({
      next: (user) => {
        this.currentUser.set(user);
        this.profileForm.patchValue({ full_name: user.full_name ?? '' });
        this.profileForm.markAsPristine();
      },
      error: () => this.toastr.error(this.translate.instant('PROFILE.LOAD_FAIL')),
    });
  }

  canDeactivate(): boolean {
    return !this.passwordForm.dirty && !this.profileForm.dirty;
  }

  onSaveProfile(): void {
    if (this.profileForm.invalid) {
      this.profileForm.markAllAsTouched();
      return;
    }
    const user = this.currentUser();
    if (!user) return;

    this.profileSaving.set(true);
    const full_name = this.profileForm.getRawValue().full_name.trim();
    this.userService.updateMe({ full_name }).subscribe({
      next: (updated) => {
        this.profileSaving.set(false);
        this.currentUser.set(updated);
        this.profileForm.patchValue({ full_name: updated.full_name });
        this.profileForm.markAsPristine();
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
}
