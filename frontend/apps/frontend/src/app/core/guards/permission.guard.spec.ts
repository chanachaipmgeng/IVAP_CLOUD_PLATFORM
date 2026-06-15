import { TestBed } from '@angular/core/testing';
import { Router, UrlTree } from '@angular/router';
import { of } from 'rxjs';

import { permissionGuard } from './permission.guard';
import { RbacService } from '../services/rbac.service';
import { TokenService } from '../services/token.service';

function setup(opts: { hasPerm: boolean; role: string }) {
  const urlTree = {} as UrlTree;
  const createUrlTree = vi.fn(() => urlTree);
  TestBed.configureTestingModule({
    providers: [
      {
        provide: RbacService,
        useValue: {
          ensureLoaded: () => of(void 0),
          hasAnyPermission: () => opts.hasPerm,
        },
      },
      { provide: TokenService, useValue: { getRole: () => opts.role } },
      { provide: Router, useValue: { createUrlTree } },
    ],
  });
  return { createUrlTree, urlTree };
}

function run(): Promise<unknown> {
  const guard = permissionGuard('events:read');
  return new Promise((resolve) =>
    TestBed.runInInjectionContext(() =>
      (guard({} as never, {} as never) as ReturnType<typeof of>).subscribe(resolve),
    ),
  );
}

describe('permissionGuard', () => {
  it('allows when the user has a required permission', async () => {
    setup({ hasPerm: true, role: 'user' });
    expect(await run()).toBe(true);
  });

  it('allows a platform superadmin even without the tenant permission', async () => {
    setup({ hasPerm: false, role: 'superadmin' });
    expect(await run()).toBe(true);
  });

  it('redirects to the dashboard when lacking the permission', async () => {
    const { createUrlTree, urlTree } = setup({ hasPerm: false, role: 'user' });
    expect(await run()).toBe(urlTree);
    expect(createUrlTree).toHaveBeenCalledWith(['/app/dashboard']);
  });
});
