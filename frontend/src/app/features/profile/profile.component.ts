import { Component, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { ToastrService } from 'ngx-toastr';
import { AuthService } from '../../core/services/auth.service';
import { UserResponse } from '../../core/models';
import { AuthFieldComponent } from '../auth/auth-field.component';
import { PasswordStrengthMeterComponent } from '../../shared/components/password-strength-meter/password-strength-meter.component';
import { SkeletonLoaderComponent } from '../../shared/components/skeleton-loader/skeleton-loader.component';
import { UnsavedChangesGuard, CanComponentDeactivate } from '../../core/guards/unsaved-changes.guard';

@Component({
  selector: 'app-profile',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    ReactiveFormsModule,
    TranslateModule,
    MatButtonModule,
    MatIconModule,
    AuthFieldComponent,
    PasswordStrengthMeterComponent,
    SkeletonLoaderComponent
  ],
  templateUrl: './profile.component.html',
})
export class ProfileComponent implements OnInit, CanComponentDeactivate {
  private fb = inject(FormBuilder);
  private authService = inject(AuthService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  currentUser = signal<UserResponse | null>(null);
  loading = signal(false);

  passwordForm = this.fb.nonNullable.group({
    oldPassword: ['', Validators.required],
    newPassword: ['', [Validators.required, Validators.minLength(8)]],
    confirmPassword: ['', Validators.required],
  });

  ngOnInit(): void {
    this.authService.getMe().subscribe({
      next: (user) => this.currentUser.set(user),
      error: () => this.toastr.error(this.translate.instant('PROFILE.LOAD_FAIL'))
    });
  }

  canDeactivate(): boolean {
    return !this.passwordForm.dirty;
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
      }
    });
  }
}
