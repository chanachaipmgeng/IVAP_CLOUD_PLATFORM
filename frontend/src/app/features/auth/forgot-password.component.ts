import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { AuthService } from '../../core/services/auth.service';
import { AuthFeaturePanelComponent } from './auth-feature-panel.component';
import { AuthToolbarComponent } from './auth-toolbar.component';

@Component({
  selector: 'app-forgot-password',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    MatFormFieldModule,
    MatInputModule,
    MatButtonModule,
    MatIconModule,
    TranslateModule,
    RouterLink,
    AuthFeaturePanelComponent,
    AuthToolbarComponent,
  ],
  templateUrl: './forgot-password.component.html',
  styleUrls: ['./auth-shell.scss', './auth-page.scss'],
})
export class ForgotPasswordComponent {
  private fb = inject(FormBuilder);
  private authService = inject(AuthService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  loading = signal(false);
  submitted = signal(false);
  lastMessage = signal('');

  form = this.fb.nonNullable.group({
    email: ['', [Validators.required, Validators.email]],
  });

  onSubmit(): void {
    if (this.form.invalid) return;
    this.loading.set(true);
    const { email } = this.form.getRawValue();
    this.authService.forgotPassword({ email }).subscribe({
      next: (res) => {
        this.loading.set(false);
        this.submitted.set(true);
        this.lastMessage.set(res.message);
        this.toastr.success(
          res.message || this.translate.instant('AUTH.FORGOT_SUCCESS'),
          this.translate.instant('AUTH.FORGOT_SUCCESS_TITLE'),
        );
      },
      error: (err) => {
        this.loading.set(false);
        const msg =
          err.error?.detail ||
          err.error?.message ||
          this.translate.instant('AUTH.FORGOT_FAIL');
        this.toastr.error(msg, this.translate.instant('COMMON.ERROR'));
      },
    });
  }
}
