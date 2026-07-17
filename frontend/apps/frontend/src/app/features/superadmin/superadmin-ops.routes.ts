import { Route } from '@angular/router';
import { SuperadminOpsLayoutComponent } from './superadmin-ops-layout.component';

/** Preserves `/superadmin/{segment}` URLs while sharing the ops left rail. */
export function superadminOpsChild(
  path: string,
  loadComponent: NonNullable<Route['loadComponent']>,
): Route {
  return {
    path,
    component: SuperadminOpsLayoutComponent,
    children: [{ path: '', loadComponent }],
  };
}
