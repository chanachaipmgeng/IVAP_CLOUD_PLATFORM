import {
  emailDomainsToString,
  parseEmailDomains,
  patchSsoFormFromProvider,
  ssoConfigFromForm,
} from './sso-provider-config.util';

describe('sso-provider-config.util', () => {
  it('parses and stringifies email domains', () => {
    expect(parseEmailDomains(' a.com, b.com ,')).toEqual(['a.com', 'b.com']);
    expect(emailDomainsToString(['x.com', ' '])).toBe('x.com');
    expect(emailDomainsToString(null)).toBe('');
  });

  it('builds config from form and patches from provider', () => {
    const cfg = ssoConfigFromForm({
      name: 'Okta',
      provider_type: 'oidc',
      issuer_url: ' https://issuer ',
      client_id: ' cid ',
      client_secret: 'sec',
      email_domains: 'a.com',
      is_active: true,
    });
    expect(cfg['client_id']).toBe('cid');
    expect(cfg['client_secret']).toBe('sec');
    expect(cfg['email_domains']).toEqual(['a.com']);

    const empty = patchSsoFormFromProvider(null);
    expect(empty.name).toBe('');
    const patched = patchSsoFormFromProvider({
      name: 'P',
      provider_type: 'oidc',
      is_active: true,
      config: { issuer_url: 'https://i', client_id: 'c', email_domains: ['a.com'] },
    } as never);
    expect(patched.client_secret).toBe('');
    expect(patched.email_domains).toBe('a.com');
  });
});
