import { TestBed } from '@angular/core/testing';
import { Router } from '@angular/router';

import { authGuard } from './auth.guard';
import { TokenService } from '../services/token.service';

function setup(isAuthenticated: boolean) {
  const navigate = vi.fn();
  TestBed.configureTestingModule({
    providers: [
      { provide: TokenService, useValue: { isAuthenticated: () => isAuthenticated } },
      { provide: Router, useValue: { navigate } },
    ],
  });
  return { navigate };
}

const run = () =>
  TestBed.runInInjectionContext(() => authGuard({} as never, {} as never));

describe('authGuard', () => {
  it('allows an authenticated user', () => {
    setup(true);
    expect(run()).toBe(true);
  });

  it('redirects an unauthenticated user to /login and blocks', () => {
    const { navigate } = setup(false);
    expect(run()).toBe(false);
    expect(navigate).toHaveBeenCalledWith(['/login']);
  });
});
