# Security

## In place

- Passwords hashed with scrypt; identical response for unknown user and wrong password.
- Short-lived JWTs in headers, single-use refresh tokens, server-side revocation.
- RBAC read from the database on every admin request.
- Pydantic validation with unknown fields rejected; submitted values never echoed in errors.
- SQLAlchemy parameterized queries; `LIKE` wildcards escaped.
- Supplier credentials encrypted with Fernet; values are never returned by any endpoint.
- Rate limiting per visitor on every route (`RATE_LIMIT_DEFAULTS`), stricter on sign-in and
  sign-up (per account and per address). The storefront forwards each visitor's address with a
  shared secret (`STOREFRONT_KEY`); without the secret, a forwarded address is ignored.
- Restricted CORS, trusted hosts, security headers.
- Secrets from environment variables; placeholders and weak secrets refused at startup.
- Audit log of logins and catalog, brand, supplier and pricing changes, return decisions, return
  parcels and return terms.
- Webhooks: Stripe and Syncee bodies are checked with HMAC-SHA256 in constant time before they
  are read; without a configured key every call is refused. Each event id is handled once, and a
  Syncee event only names what changed: the state is read again from Syncee, so a replayed or
  late event cannot restore an older state. Bodies are capped at 256 KB.
- Supplier photos are fetched server-side only over https on port 443, from hosts that resolve
  to public addresses, without following redirects, and within a size limit.
- Links typed in the back office and shown on the storefront (return labels, evidence, images)
  must be http or https; a size-guide source is a link only when it starts with http(s).
- Customers reach only their own orders (an unknown and a foreign order number answer the same
  404); an exchange can only name another active size or colour of the item bought.

The API accepts tokens only in the `Authorization` header, so it is not exposed to CSRF.

- Storefront sessions in `httpOnly`, `SameSite=Lax` cookies; Next.js server actions check the
  request origin. Set `COOKIE_SECURE=true` on the storefront behind HTTPS.
- Password change and account deactivation end existing sessions.

## Missing before production

- DNS pinning for supplier photo downloads: the host is resolved once to check it and again to
  connect, so a supplier controlling its DNS could in theory point the second lookup to an
  internal https service (blind GET, response used only as an image). Connect to the checked
  address before accepting supplier catalogs from untrusted sources.
- Account lockout, email verification, password reset, administrator MFA.
- Encryption key rotation.
- Purge of expired revoked tokens.
- Penetration test and privacy/legal review. No compliance claim is made.

## Checks

```bash
bandit -r app
pip-audit -r requirements/base.txt
pytest -m security   # includes: a signed-in customer gets 403 on every admin route
```
