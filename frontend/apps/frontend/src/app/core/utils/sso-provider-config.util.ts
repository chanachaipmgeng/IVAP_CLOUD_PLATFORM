import { SsoProviderResponse } from '@app/core/models';

export interface SsoProviderFormValue {
  name: string;
  provider_type: 'oidc' | 'saml';
  issuer_url: string;
  client_id: string;
  client_secret: string;
  email_domains: string;
  is_active: boolean;
}

export function parseEmailDomains(raw: string): string[] {
  return raw
    .split(',')
    .map((d) => d.trim())
    .filter(Boolean);
}

export function emailDomainsToString(domains: unknown): string {
  if (!Array.isArray(domains)) return '';
  return domains.map((d) => String(d).trim()).filter(Boolean).join(', ');
}

export function ssoConfigFromForm(
  value: SsoProviderFormValue,
  existing?: Record<string, unknown> | null,
): Record<string, unknown> {
  const emailDomains = parseEmailDomains(value.email_domains);
  const config: Record<string, unknown> = {
    ...(existing ?? {}),
    ...(value.issuer_url.trim() ? { issuer_url: value.issuer_url.trim() } : {}),
    client_id: value.client_id.trim(),
    ...(emailDomains.length ? { email_domains: emailDomains } : {}),
  };
  const secret = value.client_secret.trim();
  if (secret) {
    config['client_secret'] = secret;
  } else if (!existing) {
    config['client_secret'] = '';
  }
  return config;
}

export function patchSsoFormFromProvider(provider: SsoProviderResponse | null): Partial<SsoProviderFormValue> {
  if (!provider) {
    return {
      name: '',
      provider_type: 'oidc',
      issuer_url: '',
      client_id: '',
      client_secret: '',
      email_domains: '',
      is_active: false,
    };
  }
  const cfg = provider.config ?? {};
  return {
    name: provider.name,
    provider_type: provider.provider_type as 'oidc' | 'saml',
    issuer_url: String(cfg['issuer_url'] ?? ''),
    client_id: String(cfg['client_id'] ?? ''),
    client_secret: '',
    email_domains: emailDomainsToString(cfg['email_domains']),
    is_active: provider.is_active,
  };
}
