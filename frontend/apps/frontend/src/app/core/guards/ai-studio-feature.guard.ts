import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { map, catchError, of } from 'rxjs';
import { FeatureFlagsService } from '../services/feature-flags.service';

/** Redirect to dashboard when ``ENABLE_AI_STUDIO`` is off; fail-open if the flags request errors. */
export const aiStudioFeatureGuard: CanActivateFn = () => {
  const flagsSvc = inject(FeatureFlagsService);
  const router = inject(Router);
  return flagsSvc.getFlags().pipe(
    map((flags) => {
      if (flags['ENABLE_AI_STUDIO'] === false) {
        router.navigate(['/app/dashboard']);
        return false;
      }
      return true;
    }),
    catchError(() => of(true)),
  );
};
