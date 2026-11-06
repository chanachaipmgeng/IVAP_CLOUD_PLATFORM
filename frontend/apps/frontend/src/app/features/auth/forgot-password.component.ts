import { Component, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { AuthService } from '@app/core/services/auth.service';
import { AuthFeaturePanelComponent } from './auth-feature-panel.component';
import { AuthToolbarComponent } from './auth-toolbar.component';
import { AuthFieldComponent } from '@app/shared/components/auth-field/auth-field.component';

@Component({
  selector: 'app-forgot-password',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [
    ReactiveFormsModule,
    MatButtonModule,
    MatIconModule,
    TranslateModule,
    RouterLink,
    AuthFeaturePanelComponent,
    AuthToolbarComponent,
    AuthFieldComponent,
  ],
  templateUrl: './forgot-password.component.html',
  styleUrls: ['./auth-shell.scss', './auth-page.scss'],
})
export class ForgotPasswordComponent implements OnInit, OnDestroy {
  private fb = inject(FormBuilder);
  private authService = inject(AuthService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  loading = signal(false);
  submitted = signal(false);
  lastMessage = signal('');
  currentTime = signal('');
  private timeInterval: ReturnType<typeof setInterval> | null = null;

  form = this.fb.nonNullable.group({
    email: ['', [Validators.required, Validators.email]],
  });

  ngOnInit(): void {
    this.updateTime();
    this.timeInterval = setInterval(() => this.updateTime(), 1000);
  }

  ngOnDestroy(): void {
    if (this.timeInterval) clearInterval(this.timeInterval);
  }

  private updateTime(): void {
    this.currentTime.set(new Date().toLocaleTimeString('en-US', { hour12: false }));
  }

  onSubmit(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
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
