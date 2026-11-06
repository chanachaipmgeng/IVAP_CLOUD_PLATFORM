# SSO OIDC (platform + tenant IdP)

Feature flag: **`ENABLE_SSO_LOGIN=1`**. When off, discover returns `[]` and start/callback reject.

## Env IdP (deploy-level)

| Variable | Required | Notes |
|----------|----------|-------|
| `OIDC_ISSUER` | yes (for env IdP) | Issuer base URL (`.well-known/openid-configuration`) |
| `OIDC_CLIENT_ID` | yes | OAuth client id |
| `OIDC_CLIENT_SECRET` | recommended | Also supports `OIDC_CLIENT_SECRET_FILE` |
| `OIDC_REDIRECT_URI` | recommended | Defaults to `{SSO_API_PUBLIC_URL}/api/v1/auth/sso/callback` |
| `OIDC_JIT_COMPANY_ID` | for JIT | Tenant UUID new users are mapped into |
| `OIDC_JIT_DEFAULT_ROLE` | no | `user` (default) or `company_admin` |
| `OIDC_EMAIL_DOMAINS` | no | Comma list; empty = match any domain on discover |
| `OIDC_DISPLAY_NAME` | no | Label in discover (default `Company SSO`) |

Env provider id (sentinel): `00000000-0000-4000-8000-000000000001`.

## Tenant IdP (DB)

Company admins manage rows via `/api/v1/enterprise/sso-providers`. Config JSON:

```json
{
  "issuer_url": "https://idp.example.com",
  "client_id": "…",
  "client_secret": "…",
  "email_domains": ["acme.com"],
  "jit_provisioning": true,
  "default_role": "user",
  "scopes": "openid email profile"
}
```

## Flow

1. `GET /api/v1/auth/sso/discover?email=` → matching providers (env + DB).
2. `GET /api/v1/auth/sso/{provider_id}/start` → 302 to IdP (state stored in Redis 10m).
3. IdP → `GET /api/v1/auth/sso/callback?code=&state=` → token exchange + userinfo.
4. User lookup by `(email, company_id)`. Missing + JIT on → create user (random unusable password) + RBAC role + audit `auth.sso_jit_provision`.
5. Issue IVAP JWTs; redirect SPA `/auth/sso-complete?access_token=…`.

## Notes

- Legacy `SSO_OIDC_REDIRECT_URI` / `SSO_API_PUBLIC_URL` still work as fallbacks.
- SPA return base: `SSO_FRONTEND_REDIRECT_URL` or first `CORS_ORIGINS` entry.
