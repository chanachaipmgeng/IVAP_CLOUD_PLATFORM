import { HttpInterceptorFn } from '@angular/common/http';
import { inject, Injector } from '@angular/core';
import { Router } from '@angular/router';
import { catchError, throwError } from 'rxjs';
import { TokenService } from '../services/token.service';

export const authInterceptor: HttpInterceptorFn = (req, next) => {
  const tokenService = inject(TokenService);
  const injector = inject(Injector);

  const token = tokenService.getToken();

  const authReq = token
    ? req.clone({ setHeaders: { Authorization: `Bearer ${token}` } })
    : req;

  return next(authReq).pipe(
    catchError((error) => {
      const isLoginRequest = req.url.includes('/auth/login');
      if (error.status === 401 && !isLoginRequest) {
        tokenService.removeToken();
        const router = injector.get(Router);
        const path = router.url.split('?')[0] || '/';
        if (path.startsWith('/app') || path.startsWith('/superadmin')) {
          void router.navigate(['/login'], { queryParams: { reason: 'session_expired' } });
        }
      }
      return throwError(() => error);
    })
  );
};
