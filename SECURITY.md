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
- Audit log of logins and catalog, brand, supplier and pricing changes.

The API accepts tokens only in the `Authorization` header, so it is not exposed to CSRF.

- Storefront sessions in `httpOnly`, `SameSite=Lax` cookies; Next.js server actions check the
  request origin. Set `COOKIE_SECURE=true` on the storefront behind HTTPS.
- Password change and account deactivation end existing sessions.

## Missing before production

- Webhook signature verification (no webhooks yet).
- Account lockout, email verification, password reset, administrator MFA.
- Encryption key rotation.
- Purge of expired revoked tokens.
- Penetration test and privacy/legal review. No compliance claim is made.

## Checks

```bash
bandit -r app
pip-audit -r requirements/base.txt
```
