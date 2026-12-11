# Branvas

**Status:** WAITING_FOR_SUPPLIER_ACCESS and MANUAL_MODE. The adapter declares **no capability** and
sends **no request**. Nothing is connected.

## Official pages

- <https://branvas.com/integrations/api-integration> (read on 2026-12-11)
- Help centre: <https://faq.branvas.com> · Contact: <https://branvas.com/contact>

The page advertises a REST API (catalog, orders, tracking, webhooks, sandbox, free access) but
publishes **no base URL, endpoint, authentication scheme, payload, rate limit or webhook
signature**, and no public developer documentation was found.

## Authentication and credentials

Unknown. `BRANVAS_API_BASE_URL`, `BRANVAS_API_KEY` and `BRANVAS_API_SECRET` are placeholders in
`.env.example`; **the code reads none of them**.

## Supported operations

None by API. In manual mode: type items in *Admin > Fournisseurs > Branvas*, review quality, create
drafts, place orders on Branvas yourself, then record the reference and tracking in
*Admin > Commandes*. Webhooks are not accepted.

## Returns

Not documented beyond "free replacements" for damaged items; no window or claim deadline found.
No policy is recorded, so claim deadlines show as unknown.

## To finish the integration

1. Open an account and request API documentation and sandbox access.
2. Record authentication, endpoints, idempotency, rate limits, webhook signature, return terms.
3. Implement `BranvasAdapter` (`app/infrastructure/suppliers/pending.py`) and its mocked tests.
4. Add a webhook route only if signatures are documented.

## Open questions for Branvas

Documentation link? Sandbox? Authentication? Idempotency on order creation? Order cancellation?
Webhook signature? Return and claim deadlines? Material evidence per SKU?
