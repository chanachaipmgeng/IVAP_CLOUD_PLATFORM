import { Component, inject, OnInit, signal } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ToastrService } from 'ngx-toastr';
import { AuthService } from '../../core/services/auth.service';
import { TokenService } from '../../core/services/token.service';

@Component({
  selector: 'app-sso-complete',
  standalone: true,
  imports: [MatIconModule, TranslateModule],
  template: `
    <div class="min-h-screen flex items-center justify-center p-6" style="background: var(--bg-primary);">
      <div class="text-center space-y-4 max-w-md">
        @if (error()) {
          <span class="icon-tile icon-tile--3xl block mx-auto" style="color: var(--accent-red);">
            <mat-icon>error_outline</mat-icon>
          </span>
          <p class="text-sm m-0" style="color: var(--text-secondary);">{{ error() }}</p>
        } @else {
          <span class="spinner inline-block" aria-hidden="true"></span>
          <p class="text-sm m-0" style="color: var(--text-secondary);">{{ 'AUTH.SSO_COMPLETING' | translate }}</p>
        }
      </div>
    </div>
  `,
  styles: `
    .spinner {
      width: 2rem;
      height: 2rem;
      border: 2px solid var(--border-color);
      border-top-color: var(--accent-cyan);
      border-radius: 50%;
      animation: spin 0.8s linear infinite;
    }
    @keyframes spin {
      to { transform: rotate(360deg); }
    }
  `,
})
export class SsoCompleteComponent implements OnInit {
  private route = inject(ActivatedRoute);
  private router = inject(Router);
  private authService = inject(AuthService);
  private tokenService = inject(TokenService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  error = signal<string | null>(null);

  ngOnInit(): void {
    const token = this.route.snapshot.queryParamMap.get('access_token')?.trim();
    const refresh = this.route.snapshot.queryParamMap.get('refresh_token')?.trim();
    if (!token) {
      this.error.set(this.translate.instant('AUTH.SSO_MISSING_TOKEN'));
      this.toastr.error(this.error()!);
      void this.router.navigate(['/login']);
      return;
    }
    this.authService.completeSsoLogin(token, true, refresh || null);
    this.toastr.success(
      this.translate.instant('TOAST.LOGIN_SUCCESS'),
      this.translate.instant('TOAST.LOGIN_SUCCESS_TITLE'),
    );
    const role = this.tokenService.getRole();
    if (role === 'superadmin') {
      void this.router.navigate(['/superadmin/companies']);
    } else {
      void this.router.navigate(['/app/dashboard']);
    }
  }
}
