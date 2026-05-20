import { Component, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { AuthService } from '../../core/services/auth.service';
import { TokenService } from '../../core/services/token.service';
import { AuthFeaturePanelComponent } from './auth-feature-panel.component';
import { AuthToolbarComponent } from './auth-toolbar.component';

@Component({
  selector: 'app-login',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    MatFormFieldModule,
    MatInputModule,
    MatButtonModule,
    MatIconModule,
    MatCheckboxModule,
    TranslateModule,
    RouterLink,
    AuthFeaturePanelComponent,
    AuthToolbarComponent,
  ],
  templateUrl: './login.component.html',
  styleUrls: ['./auth-shell.scss', './auth-page.scss'],
})
export class LoginComponent implements OnInit, OnDestroy {
  private fb = inject(FormBuilder);
  private authService = inject(AuthService);
  private tokenService = inject(TokenService);
  private router = inject(Router);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  hidePassword = signal(true);
  loading = signal(false);
  currentTime = signal('');
  private timeInterval: ReturnType<typeof setInterval> | null = null;

  form = this.fb.nonNullable.group({
    email: ['', [Validators.required, Validators.email]],
    password: ['', [Validators.required, Validators.minLength(8)]],
    remember: [false],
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
    if (this.form.invalid) return;
    this.loading.set(true);
    const { email, password, remember } = this.form.getRawValue();
    this.authService.login({ email, password }, remember).subscribe({
      next: () => {
        this.toastr.success(
          this.translate.instant('TOAST.LOGIN_SUCCESS'),
          this.translate.instant('TOAST.LOGIN_SUCCESS_TITLE'),
        );
        const role = this.tokenService.getRole();
        if (role === 'superadmin') {
          this.router.navigate(['/superadmin/companies']);
        } else {
          this.router.navigate(['/app/dashboard']);
        }
      },
      error: (err) => {
        this.loading.set(false);
        let errorMsg = this.translate.instant('TOAST.LOGIN_FAIL_DEFAULT');
        if (err.error && typeof err.error === 'object' && err.error.detail) {
          errorMsg = err.error.detail;
        } else if (err.status === 502 || err.status === 504) {
          errorMsg = this.translate.instant('TOAST.LOGIN_FAIL_BAD_GATEWAY');
        } else if (err.status === 0) {
          errorMsg = this.translate.instant('TOAST.LOGIN_FAIL_NETWORK');
        }
        this.toastr.error(errorMsg, this.translate.instant('TOAST.LOGIN_FAIL_TITLE'));
      },
    });
  }
}
