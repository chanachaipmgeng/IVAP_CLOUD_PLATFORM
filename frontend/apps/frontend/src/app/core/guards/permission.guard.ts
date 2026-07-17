import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { map } from 'rxjs/operators';

import { RbacService } from '../services/rbac.service';
import { TokenService } from '../services/token.service';

/** Route guard — requires at least one of the given permissions (legacy role fallback). */
export function permissionGuard(...permissions: string[]): CanActivateFn {
  return () => {
    const rbac = inject(RbacService);
    const router = inject(Router);
    const token = inject(TokenService);

    return rbac.ensureLoaded().pipe(
      map(() => {
        if (rbac.hasAnyPermission(...permissions)) {
          return true;
        }
        // Platform superadmin without tenant context
        if (token.getRole() === 'superadmin') {
          return true;
        }
        return router.createUrlTree(['/app/dashboard']);
      }),
    );
  };
}
