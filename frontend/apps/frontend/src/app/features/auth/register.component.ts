import { Component, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { AuthService } from '@app/core/services/auth.service';
import { AuthFeaturePanelComponent } from './auth-feature-panel.component';
import { AuthToolbarComponent } from './auth-toolbar.component';
import { AuthFieldComponent } from '@app/shared/components/auth-field/auth-field.component';

@Component({
  selector: 'app-register',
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
  templateUrl: './register.component.html',
  styleUrls: ['./auth-shell.scss', './auth-page.scss'],
})
export class RegisterComponent implements OnInit, OnDestroy {
  private fb = inject(FormBuilder);
  private authService = inject(AuthService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  loading = signal(false);
  submitted = signal(false);
  currentTime = signal('');
  private timeInterval: ReturnType<typeof setInterval> | null = null;

  form = this.fb.nonNullable.group({
    full_name: ['', [Validators.required, Validators.minLength(2)]],
    email: ['', [Validators.required, Validators.email]],
    company_name: ['', [Validators.required, Validators.minLength(2)]],
    phone: [''],
    message: [''],
    accept_terms: [false, Validators.requiredTrue],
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
    const raw = this.form.getRawValue();
    this.authService
      .requestAccess({
        email: raw.email,
        full_name: raw.full_name,
        company_name: raw.company_name,
        phone: raw.phone.trim() || undefined,
        message: raw.message.trim() || undefined,
      })
      .subscribe({
        next: (res) => {
          this.loading.set(false);
          this.submitted.set(true);
          this.toastr.success(
            res.message || this.translate.instant('AUTH.REGISTER_SUCCESS'),
            this.translate.instant('AUTH.REGISTER_SUCCESS_TITLE'),
          );
        },
        error: (err) => {
          this.loading.set(false);
          const msg =
            err.error?.detail ||
            err.error?.message ||
            this.translate.instant('AUTH.REGISTER_FAIL');
          this.toastr.error(msg, this.translate.instant('COMMON.ERROR'));
        },
      });
  }
}
