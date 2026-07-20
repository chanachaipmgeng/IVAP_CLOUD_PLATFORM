import { HttpRequest, HttpHandlerFn, HttpEvent } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { Router } from '@angular/router';
import { of, throwError } from 'rxjs';

import { authInterceptor } from './auth.interceptor';
import { TokenService } from '../services/token.service';

function setup(opts: { token: string | null; routerUrl?: string }) {
  const removeToken = vi.fn();
  const navigate = vi.fn();
  TestBed.configureTestingModule({
    providers: [
      {
        provide: TokenService,
        useValue: { getToken: () => opts.token, removeToken },
      },
      { provide: Router, useValue: { url: opts.routerUrl ?? '/app/x', navigate } },
    ],
  });
  return { removeToken, navigate };
}

function call(req: HttpRequest<unknown>, next: HttpHandlerFn) {
  return TestBed.runInInjectionContext(() => authInterceptor(req, next));
}

describe('authInterceptor', () => {
  it('attaches a Bearer header when a token is present', () => {
    setup({ token: 'TKN' });
    const next = vi.fn<HttpHandlerFn>((r) => of(r as unknown as HttpEvent<unknown>));
    call(new HttpRequest('GET', '/api/v1/events'), next).subscribe();
    const sent = next.mock.calls[0][0] as HttpRequest<unknown>;
    expect(sent.headers.get('Authorization')).toBe('Bearer TKN');
  });

  it('leaves the request unmodified when there is no token', () => {
    setup({ token: null });
    const next = vi.fn<HttpHandlerFn>((r) => of(r as unknown as HttpEvent<unknown>));
    call(new HttpRequest('GET', '/api/v1/events'), next).subscribe();
    const sent = next.mock.calls[0][0] as HttpRequest<unknown>;
    expect(sent.headers.has('Authorization')).toBe(false);
  });

  it('clears the token and redirects on a 401 from an app route', () => {
    const { removeToken, navigate } = setup({ token: 'TKN', routerUrl: '/app/events' });
    const next = vi.fn<HttpHandlerFn>(() => throwError(() => ({ status: 401 })));
    call(new HttpRequest('GET', '/api/v1/events'), next).subscribe({ error: () => undefined });
    expect(removeToken).toHaveBeenCalled();
    expect(navigate).toHaveBeenCalledWith(['/login'], {
      queryParams: { reason: 'session_expired' },
    });
  });

  it('does not clear the token for a 401 on the login request', () => {
    const { removeToken } = setup({ token: null });
    const next = vi.fn<HttpHandlerFn>(() => throwError(() => ({ status: 401 })));
    call(new HttpRequest('POST', '/api/v1/auth/login', {}), next).subscribe({
      error: () => undefined,
    });
    expect(removeToken).not.toHaveBeenCalled();
  });
});
