import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { TokenService } from '../services/token.service';

export const tenantGuard: CanActivateFn = () => {
  const tokenService = inject(TokenService);
  const router = inject(Router);

  if (tokenService.getRole() !== 'superadmin') {
    return true;
  }

  router.navigate(['/superadmin/companies']);
  return false;
};
