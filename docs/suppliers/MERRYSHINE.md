# Merryshine

**Status:** WAITING_FOR_SUPPLIER_ACCESS and MANUAL_MODE. The adapter declares **no capability** and
sends **no request**. Nothing is connected.

## Official pages

- <https://www.merryshinewholesale.com/pages/dropshipping-service> (read on 2026-12-11)
- Refund policy: <https://www.merryshinewholesale.com/policies/refund-policy>

An AccessKey, a Secret and the API manual (interfaces, parameters, signature rules) are issued
**after partnership approval**. Nothing technical is public. No account or API fee is advertised.

## Authentication and credentials

Unknown signature algorithm. `MERRYSHINE_API_BASE_URL`, `MERRYSHINE_ACCESS_KEY` and
`MERRYSHINE_SECRET` are placeholders in `.env.example`; **the code reads none of them**.

## Supported operations

None by API. Manual mode as for Branvas: items, quality review, drafts, hand-placed orders,
hand-entered tracking. No webhook.

## Returns

The refund policy of their store mentions 30 days, 7 days for visible defects and a 90-day
warranty; it does not say that it applies to dropshipping orders. **Not recorded** in the platform:
confirm the dropshipping terms, then save them with `PUT /admin/suppliers/{id}/return-policy`.

## To finish the integration

1. Submit the partnership application yourself (the platform does not do it).
2. With the manual: implement `MerryshineAdapter` in `app/infrastructure/suppliers/pending.py`,
   with mocked tests, using only what the manual states.

## Open questions for Merryshine

Sandbox? Idempotency? Cancellation? Callbacks and their signature? Rate limits? Dropshipping
return terms? 316L and 925 test reports per batch?
