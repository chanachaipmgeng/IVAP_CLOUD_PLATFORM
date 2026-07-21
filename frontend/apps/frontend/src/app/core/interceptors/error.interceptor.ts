import { HttpInterceptorFn } from '@angular/common/http';
import { inject, Injector } from '@angular/core';
import { Router } from '@angular/router';
import { ToastrService } from 'ngx-toastr';
import { TranslateService } from '@ngx-translate/core';
import { catchError, throwError } from 'rxjs';

/**
 * Global HTTP error interceptor — centralizes error toasts.
 * Works alongside `authInterceptor` (which handles 401).
 *
 * Throttle: skip repeat toasts within 4 seconds for the same status.
 */
let lastErrorToastAt = 0;
const ERROR_TOAST_THROTTLE_MS = 4000;

export const errorInterceptor: HttpInterceptorFn = (req, next) => {
  const toastr = inject(ToastrService);
  const injector = inject(Injector);

  return next(req).pipe(
    catchError((error) => {
      if (error.status === 401) {
        return throwError(() => error);
      }

      // The token owes a TOTP enrollment (mfa_pending): the API refuses
      // everything except the enrollment endpoints, so a stale tab would
      // otherwise sit there failing every call. Push it to setup once.
      if (error.status === 403 && error.error?.detail === 'MFA_ENROLLMENT_REQUIRED') {
        const router = injector.get(Router);
        if (!router.url.includes('/profile')) {
          const translate = injector.get(TranslateService);
          toastr.warning(
            translate.instant('PROFILE.MFA_ENROLLMENT_REQUIRED'),
            translate.instant('PROFILE.MFA_ENROLLMENT_REQUIRED_TITLE'),
            { timeOut: 8000 },
          );
          const home = router.url.startsWith('/superadmin') ? '/superadmin' : '/app';
          router.navigate([`${home}/profile`]);
        }
        return throwError(() => error);
      }

      const now = Date.now();
      const shouldToast = now - lastErrorToastAt >= ERROR_TOAST_THROTTLE_MS;

      if (shouldToast) {
        // Lazily inject TranslateService to prevent NG0200 Circular Dependency
        // when TranslateHttpLoader uses HttpClient.
        const translate = injector.get(TranslateService);
        
        switch (error.status) {
          case 0:
            lastErrorToastAt = now;
            toastr.error(
              translate.instant('ERROR.NETWORK_TOAST_MESSAGE'),
              translate.instant('ERROR.NETWORK_TOAST_TITLE'),
              { timeOut: 6000, progressBar: true },
            );
            break;

          case 429:
            lastErrorToastAt = now;
            toastr.warning(
              translate.instant('ERROR.RATE_LIMIT_MESSAGE'),
              translate.instant('ERROR.RATE_LIMIT_TITLE'),
              { timeOut: 5000, progressBar: true },
            );
            break;

          case 500:
          case 502:
          case 503:
          case 504:
            lastErrorToastAt = now;
            toastr.error(
              translate.instant('ERROR.SERVER_TOAST_MESSAGE'),
              translate.instant('ERROR.SERVER_TOAST_TITLE'),
              { timeOut: 6000, progressBar: true },
            );
            break;

          // 400, 403, 404, 409, 422 — let components surface specific messages
          default:
            break;
        }
      }

      return throwError(() => error);
    }),
  );
};
