import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { map } from 'rxjs/operators';

import { RbacService } from '../services/rbac.service';
import { TokenService } from '../services/token.service';

/** Tenant admin routes (e.g. AI models) — ``models:read`` with legacy role fallback. */
export const companyAdminGuard: CanActivateFn = () => {
  const rbac = inject(RbacService);
  const router = inject(Router);
  const token = inject(TokenService);

  return rbac.ensureLoaded().pipe(
    map(() => {
      if (rbac.hasPermission('models:read')) {
        return true;
      }
      const role = token.getRole();
      if (role === 'company_admin' || role === 'superadmin') {
        return true;
      }
      return router.createUrlTree(['/app/dashboard']);
    }),
  );
};
