import { inject, Signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { NavigationEnd, Router } from '@angular/router';
import { filter, map } from 'rxjs/operators';

/** Path-only URL for layout [@routeAnimation] bindings (stable across CD; no outlet snapshot churn). */
export function routeAnimationKeyFromUrl(url: string): string {
  return url.split('?')[0];
}

/**
 * Signal updated on NavigationEnd — use instead of `getRouteAnimationData()` in templates
 * to avoid NG0100 when nested `loadChildren` routes activate child outlets.
 */
export function injectRouteAnimationState(): Signal<string> {
  const router = inject(Router);
  const readKey = () => routeAnimationKeyFromUrl(router.url);
  return toSignal(
    router.events.pipe(
      filter((e): e is NavigationEnd => e instanceof NavigationEnd),
      map(() => readKey()),
    ),
    { initialValue: readKey() },
  );
}
