# SCIM 2.0 Users (first slice)

Base path: **`/api/v1/scim/v2`**.

## Implemented

| Method | Path | Behavior |
|--------|------|----------|
| `GET` | `/Users` | List tenant users (`filter`, `startIndex`, `count`) |
| `GET` | `/Users/{id}` | Fetch one |
| `POST` | `/Users` | Create (`userName`=email, `displayName`, `active`, optional `roles`) |
| `PUT` | `/Users/{id}` | Replace email / name / active / role |
| `PATCH` | `/Users/{id}` | `active` and `displayName` only |

Filter support (minimal): `userName eq "a@b.com"` / `emails.value eq "…"`.

Role mapping: SCIM `roles[].value` → IVAP `user` \| `company_admin` (aliases `admin` → company_admin).

Audits: `scim.user.create` / `replace` / `patch`.

## Not in this slice

Groups, bulk, ServiceProviderConfig/Schemas/ResourceTypes discovery, enterprise user extension attributes, soft-delete vs hard-delete distinction beyond `active=false`, password set via SCIM.

## Auth

1. **Bearer JWT** with permission `users:write` (tenant user), or
2. **API key** — `Authorization: Bearer aiv_…` or `X-API-Key: aiv_…`  
   Allowed when scopes are empty (unrestricted) **or** include `scim`, `users:write`, or `*`.

Company scope always comes from the JWT tenant / API key `company_id`.
