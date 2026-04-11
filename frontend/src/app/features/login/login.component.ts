import { Component, inject, OnInit, OnDestroy, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router } from '@angular/router';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { ToastrService } from 'ngx-toastr';
import { AuthService } from '../../core/services/auth.service';
import { TokenService } from '../../core/services/token.service';

@Component({
  selector: 'app-login',
  standalone: true,
  imports: [
    ReactiveFormsModule, MatFormFieldModule, MatInputModule,
    MatButtonModule, MatIconModule, MatCheckboxModule,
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
    const now = new Date();
    this.currentTime.set(now.toLocaleTimeString('en-US', { hour12: false }));
  }

  onSubmit(): void {
    if (this.form.invalid) return;
    this.loading.set(true);
    const { email, password, remember } = this.form.getRawValue();
    this.authService.login({ email, password }, remember).subscribe({
      next: () => {
        this.toastr.success('Authentication successful', 'Access Granted');
        const role = this.tokenService.getRole();
        if (role === 'superadmin') {
          this.router.navigate(['/superadmin/companies']);
        } else {
          this.router.navigate(['/app/dashboard']);
        }
      },
      error: (err) => {
        this.loading.set(false);
        let errorMsg = 'Authentication failed';
        if (err.error && typeof err.error === 'object' && err.error.detail) {
          errorMsg = err.error.detail;
        } else if (err.status === 502 || err.status === 504) {
          errorMsg = 'API Server is currently unavailable (Bad Gateway).';
        } else if (err.status === 0) {
          errorMsg = 'Cannot connect to API Server. Please check your network.';
        }
        this.toastr.error(errorMsg, 'Access Denied');
      },
    });
  }
}
