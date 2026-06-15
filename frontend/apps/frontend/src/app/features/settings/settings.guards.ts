import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { map } from 'rxjs/operators';
import { RbacService } from '../../core/services/rbac.service';
import { SystemFeaturesService } from '../../core/services/system-features.service';

/** Redirect to settings overview when RBAC permission is missing. */
export const settingsPermissionGuard =
  (permission: string): CanActivateFn =>
  () => {
    const rbac = inject(RbacService);
    const router = inject(Router);
    return rbac.ensureLoaded().pipe(
      map(() =>
        rbac.hasPermission(permission) ? true : router.createUrlTree(['/app/settings']),
      ),
    );
  };

export const settingsIntegrationGuard: CanActivateFn = () => {
  const rbac = inject(RbacService);
  const features = inject(SystemFeaturesService);
  const router = inject(Router);
  features.ensureLoaded();
  return rbac.ensureLoaded().pipe(
    map(() => {
      const flagOn = features.dataIntegration();
      const canWrite =
        rbac.hasPermission('integrations:write') || rbac.hasPermission('settings:write');
      return flagOn && canWrite ? true : router.createUrlTree(['/app/settings']);
    }),
  );
};
