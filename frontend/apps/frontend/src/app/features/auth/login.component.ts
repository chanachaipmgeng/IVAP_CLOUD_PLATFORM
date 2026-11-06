import { Component, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { debounceTime, distinctUntilChanged, filter, Subscription } from 'rxjs';
import { AuthService } from '@app/core/services/auth.service';
import { TokenService } from '@app/core/services/token.service';
import { SystemFeaturesService } from '@app/core/services/system-features.service';
import { SsoDiscoverOption } from '@app/core/models';
import { AuthFeaturePanelComponent } from './auth-feature-panel.component';
import { AuthToolbarComponent } from './auth-toolbar.component';
import { AuthFieldComponent } from '@app/shared/components/auth-field/auth-field.component';

@Component({
  selector: 'app-login',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [
    ReactiveFormsModule,
    MatButtonModule,
    MatIconModule,
    MatCheckboxModule,
    TranslateModule,
    RouterLink,
    AuthFeaturePanelComponent,
    AuthToolbarComponent,
    AuthFieldComponent,
  ],
  templateUrl: './login.component.html',
  styleUrls: ['./auth-shell.scss', './auth-page.scss'],
})
export class LoginComponent implements OnInit, OnDestroy {
  private fb = inject(FormBuilder);
  private authService = inject(AuthService);
  private tokenService = inject(TokenService);
  private router = inject(Router);
  private route = inject(ActivatedRoute);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  readonly systemFeatures = inject(SystemFeaturesService);

  hidePassword = signal(true);
  loading = signal(false);
  ssoDiscovering = signal(false);
  ssoProviders = signal<SsoDiscoverOption[]>([]);
  /** Password was accepted but the account requires a TOTP code. */
  mfaRequired = signal(false);
  currentTime = signal('');
  private timeInterval: ReturnType<typeof setInterval> | null = null;
  private emailSub: Subscription | null = null;

  form = this.fb.nonNullable.group({
    email: ['', [Validators.required, Validators.email]],
    password: ['', [Validators.required, Validators.minLength(8)]],
    otp: [''],
    remember: [false],
  });

  ngOnInit(): void {
    this.updateTime();
    this.timeInterval = setInterval(() => this.updateTime(), 1000);
    this.systemFeatures.ensureLoaded();

    const ssoError = this.route.snapshot.queryParamMap.get('sso_error');
    if (ssoError) {
      this.toastr.error(ssoError, this.translate.instant('AUTH.SSO_ERROR_TITLE'));
    }

    this.emailSub = this.form.controls.email.valueChanges.pipe(
      debounceTime(400),
      distinctUntilChanged(),
      filter(() => this.systemFeatures.ssoLogin()),
    ).subscribe((email) => this.discoverSso(email));
  }

  ngOnDestroy(): void {
    if (this.timeInterval) clearInterval(this.timeInterval);
    this.emailSub?.unsubscribe();
  }

  private discoverSso(email: string): void {
    const trimmed = (email || '').trim();
    if (!trimmed || this.form.controls.email.invalid) {
      this.ssoProviders.set([]);
      return;
    }
    this.ssoDiscovering.set(true);
    this.authService.discoverSsoProviders(trimmed).subscribe({
      next: (rows) => {
        this.ssoProviders.set(rows ?? []);
        this.ssoDiscovering.set(false);
      },
      error: () => {
        this.ssoProviders.set([]);
        this.ssoDiscovering.set(false);
      },
    });
  }

  startSso(providerId: string): void {
    this.authService.startSsoLogin(providerId, this.form.controls.email.value);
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
    const { email, password, otp, remember } = this.form.getRawValue();
    const payload = { email, password, ...(this.mfaRequired() && otp.trim() ? { otp_code: otp.trim() } : {}) };
    this.authService.login(payload, remember).subscribe({
      next: (res) => {
        const role = this.tokenService.getRole();
        const home = role === 'superadmin' ? '/superadmin' : '/app';

        // Policy requires TOTP but this account has none: the token only opens
        // the enrollment endpoints, so send them straight to setup instead of a
        // dashboard that would answer 403 to every widget.
        if (res.mfa_setup_required) {
          this.toastr.warning(
            this.translate.instant('PROFILE.MFA_ENROLLMENT_REQUIRED'),
            this.translate.instant('PROFILE.MFA_ENROLLMENT_REQUIRED_TITLE'),
            { timeOut: 8000 },
          );
          this.router.navigate([`${home}/profile`]);
          return;
        }

        this.toastr.success(
          this.translate.instant('TOAST.LOGIN_SUCCESS'),
          this.translate.instant('TOAST.LOGIN_SUCCESS_TITLE'),
        );
        this.router.navigate([role === 'superadmin' ? '/superadmin/companies' : '/app/dashboard']);
      },
      error: (err) => {
        this.loading.set(false);
        const detail = typeof err.error?.detail === 'string' ? err.error.detail : '';

        // Correct password, MFA-enabled account: switch to the OTP step.
        if (err.status === 401 && detail.toLowerCase().includes('mfa code required')) {
          this.mfaRequired.set(true);
          this.form.controls.otp.addValidators([Validators.required, Validators.minLength(6)]);
          this.form.controls.otp.updateValueAndValidity();
          this.toastr.info(
            this.translate.instant('AUTH.MFA_REQUIRED_PROMPT'),
            this.translate.instant('AUTH.MFA_TITLE'),
          );
          return;
        }
        if (err.status === 401 && detail.toLowerCase().includes('invalid mfa')) {
          this.form.controls.otp.setValue('');
          this.toastr.error(
            this.translate.instant('AUTH.MFA_INVALID'),
            this.translate.instant('AUTH.MFA_TITLE'),
          );
          return;
        }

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
