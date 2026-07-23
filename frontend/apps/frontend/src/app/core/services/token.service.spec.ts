import { TokenService } from './token.service';

/** Build an unsigned JWT carrying `payload` as its middle (base64url) segment. */
function jwt(payload: Record<string, unknown>): string {
  const b64url = btoa(JSON.stringify(payload))
    .replace(/\+/g, '-')
    .replace(/\//g, '_')
    .replace(/=+$/, '');
  return `header.${b64url}.sig`;
}

const FUTURE = Math.floor(Date.now() / 1000) + 3600;
const PAST = Math.floor(Date.now() / 1000) - 3600;

describe('TokenService', () => {
  let svc: TokenService;

  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
    svc = new TokenService();
  });

  it('reports authenticated for a non-expired token and exposes claims', () => {
    svc.saveToken(jwt({ exp: FUTURE, role: 'company_admin', permissions: ['events:read'] }));
    expect(svc.isAuthenticated()).toBe(true);
    expect(svc.isExpired()).toBe(false);
    expect(svc.getRole()).toBe('company_admin');
    expect(svc.getPermissions()).toEqual(['events:read']);
  });

  it('reports expired (and not authenticated) for a past-exp token', () => {
    svc.saveToken(jwt({ exp: PAST, role: 'user' }));
    expect(svc.isExpired()).toBe(true);
    expect(svc.isAuthenticated()).toBe(false);
  });

  it('treats a missing or malformed token as expired/unauthenticated', () => {
    expect(svc.isExpired()).toBe(true);
    expect(svc.isAuthenticated()).toBe(false);
    localStorage.setItem('access_token', 'not-a-jwt');
    expect(svc.decodeToken()).toBeNull();
  });

  it('stores with remember=false in sessionStorage only', () => {
    svc.saveToken(jwt({ exp: FUTURE }), false);
    expect(sessionStorage.getItem('access_token')).not.toBeNull();
    expect(localStorage.getItem('access_token')).toBeNull();
    expect(svc.getToken()).not.toBeNull();
  });

  it('clears claims after removeToken (cache invalidated)', () => {
    svc.saveToken(jwt({ exp: FUTURE, role: 'superadmin' }));
    expect(svc.getRole()).toBe('superadmin');
    svc.removeToken();
    expect(svc.getToken()).toBeNull();
    expect(svc.getRole()).toBeNull();
  });

  it('expiresWithinMs is true near expiry, false when far', () => {
    svc.saveToken(jwt({ exp: Math.floor(Date.now() / 1000) + 30 }));
    expect(svc.expiresWithinMs(60_000)).toBe(true);
    expect(svc.expiresWithinMs(5_000)).toBe(false);
  });

  it('reports MFA enrollment pending only when the claim is exactly true', () => {
    svc.saveToken(jwt({ exp: FUTURE, mfa_pending: true }));
    expect(svc.isMfaEnrollmentPending()).toBe(true);

    svc.saveToken(jwt({ exp: FUTURE, mfa_pending: false }));
    expect(svc.isMfaEnrollmentPending()).toBe(false);

    svc.saveToken(jwt({ exp: FUTURE })); // claim absent → not pending
    expect(svc.isMfaEnrollmentPending()).toBe(false);
  });
});
