import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { TokenService } from '../services/token.service';

const UUID_RE =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/**
 * Superadmin JWT has no tenant; they may open tenant routes only when acting on a
 * specific company (``?company_id=<uuid>``), e.g. user / face management from Companies.
 */
export const tenantGuard: CanActivateFn = () => {
  const tokenService = inject(TokenService);
  const router = inject(Router);

  if (tokenService.getRole() !== 'superadmin') {
    return true;
  }

  const cid = router.parseUrl(router.url).queryParams['company_id'];
  if (typeof cid === 'string' && UUID_RE.test(cid.trim())) {
    return true;
  }

  router.navigate(['/superadmin/companies']);
  return false;
};
