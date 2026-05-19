import { Component, inject, OnInit, OnDestroy, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router } from '@angular/router';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatMenuModule } from '@angular/material/menu';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { AuthService } from '../../core/services/auth.service';
import { TokenService } from '../../core/services/token.service';
import { ThemeService } from '../../core/services/theme.service';

@Component({
  selector: 'app-login',
  standalone: true,
  imports: [
    ReactiveFormsModule, MatFormFieldModule, MatInputModule,
    MatButtonModule, MatIconModule, MatCheckboxModule, MatMenuModule,
    TranslateModule,
  ],
  templateUrl: './login.component.html',
  styleUrl: './login.component.scss',
})
export class LoginComponent implements OnInit, OnDestroy {
  private fb = inject(FormBuilder);
  private authService = inject(AuthService);
  private tokenService = inject(TokenService);
  private router = inject(Router);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  /** Exposed for the language + theme switchers in the top-right toolbar. */
  protected readonly theme = inject(ThemeService);

  hidePassword = signal(true);
  loading = signal(false);
  currentTime = signal('');
  /** Mirrors the live language so the toolbar can highlight EN/TH without manual refresh. */
  currentLang = signal<string>('th');
  private timeInterval: ReturnType<typeof setInterval> | null = null;

  form = this.fb.nonNullable.group({
    email: ['', [Validators.required, Validators.email]],
    password: ['', [Validators.required, Validators.minLength(8)]],
    remember: [false],
  });

  ngOnInit(): void {
    this.updateTime();
    this.timeInterval = setInterval(() => this.updateTime(), 1000);
    this.currentLang.set(this.translate.currentLang || this.translate.getDefaultLang() || 'th');
  }

  ngOnDestroy(): void {
    if (this.timeInterval) clearInterval(this.timeInterval);
  }

  setLang(lang: 'en' | 'th'): void {
    this.translate.use(lang);
    this.currentLang.set(lang);
    try {
      localStorage.setItem('lang', lang);
    } catch {
      /* localStorage is unavailable (private mode) — preference applies for the session only. */
    }
  }

  private updateTime(): void {
    const now = new Date();
    this.currentTime.set(now.toLocaleTimeString('en-US', { hour12: false }));
  }

  onSubmit(): void {
    if (this.form.invalid) return;
    this.loading.set(true);
    const { email, password, remember } = this.form.getRawValue();
    this.authService.login({ email, password }, remember).subscribe({
      next: () => {
        this.toastr.success(this.translate.instant('TOAST.LOGIN_SUCCESS'), this.translate.instant('TOAST.LOGIN_SUCCESS_TITLE'));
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
