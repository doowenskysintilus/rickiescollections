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
  only to public addresses, within a size limit. The connection goes to the address that was
  checked (TLS still verifies the certificate for the host name), so a second DNS answer cannot
  point it elsewhere. Product pages read for link import follow at most 3 redirects, each one
  checked the same way.
- Links typed in the back office and shown on the storefront (return labels, evidence, images)
  must be http or https; a size-guide source is a link only when it starts with http(s).
- Customers reach only their own orders (an unknown and a foreign order number answer the same
  404); an exchange can only name another active size or colour of the item bought.

The API accepts tokens only in the `Authorization` header, so it is not exposed to CSRF.

- Storefront sessions in `httpOnly`, `SameSite=Lax` cookies; Next.js server actions check the
  request origin. Set `COOKIE_SECURE=true` on the storefront behind HTTPS.
- Password change, password reset, account deactivation and any change of two-step sign-in end
  existing sessions. A password change also cancels a reset link not yet used. Turning off
  two-step sign-in allows 5 tries a minute per account, whatever the address.
- Lockout: 10 wrong passwords or codes in a row block the account for 15 minutes. A password
  reset unlocks it.
- Password reset (1 hour) and address check (2 days) by e-mailed link: random, used once, only the
  SHA-256 is kept once the e-mail has left; a new link cancels the previous one. Asking for a reset
  gives the same answer whether or not the address has an account.
- Two-step sign-in (TOTP, RFC 6238), open to everyone and mandatory for staff in production
  (`ADMIN_MFA_REQUIRED`): every admin route refuses a session opened without a code. A code works
  once; the secret is encrypted like supplier credentials. A staff account without it can only
  reach the page that turns it on: turn it on as soon as the account is created.
- Purchase without an account: a guest is a user without a password, reachable only from the browser
  that typed the address. An address with a password, an order or saved data never opens a session;
  the e-mailed password link does.
- Daily database copy encrypted with `CREDENTIAL_ENCRYPTION_KEY`, in a private bucket; the API refuses
  to start when it is the public bucket of the photos. After a key rotation, opening an older copy
  needs the previous key.
- Encryption key rotation (`flask rotate-credentials`, see DEPLOYMENT.md) and daily purge of
  expired revoked tokens and links.

## Missing before production

- An SMTP service: without it, no reset or confirmation link leaves.
- Sign-up and purchase without an account say when an address is already known, and an unconfirmed address can still order:
  both are choices to review.
- Penetration test and privacy/legal review. No compliance claim is made.

## Checks

```bash
bandit -r app
pip-audit -r requirements/base.txt
pytest -m security   # includes: a signed-in customer gets 403 on every admin route
```
