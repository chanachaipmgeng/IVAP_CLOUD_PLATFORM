import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { TokenService } from '../services/token.service';

/** Public landing at `/` — send authenticated users to their home. */
export const landingRedirectGuard: CanActivateFn = () => {
  const tokenService = inject(TokenService);
  const router = inject(Router);

  const token = tokenService.getToken();
  if (token && !tokenService.isAuthenticated()) {
    tokenService.removeToken();
  }

  if (!tokenService.isAuthenticated()) {
    return true;
  }

  const role = tokenService.getRole();
  if (role === 'superadmin') {
    return router.createUrlTree(['/superadmin/companies']);
  }
  return router.createUrlTree(['/app/dashboard']);
};
