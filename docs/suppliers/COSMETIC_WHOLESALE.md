# Cosmetic Wholesale

**Status:** IMPLEMENTED, tested against mocked answers only. **Not CONFIGURED, never connected**:
no real call has been made with an account. WAITING_FOR_ACCESS (account approval, subscription,
funded wallet).

## Official documentation

- Dropshipping API v1: <https://cosmeticwholesale.eu> (API documentation pages)
- Production base URL `https://cosmeticwholesale.eu/api/v1`
- Staging base URL `https://cosmeticwholesale1.bookgurusapi.com/api/v1`

Read on 2026-12-18. The old Turor OMS API (`omsback.turor.org/restApi/v1`, HTTP Basic) is
deprecated: the adapter never calls it. Re-check fees and terms before activating: the site said
"free until 30 June 2027, then EUR 39 a month excluding VAT", wholesale minimum EUR 200.

## Authentication

A bearer token (`Authorization: Bearer <token>`) issued with the account. Server side only; the
adapter never logs URLs or headers.

| Setting | Meaning |
| --- | --- |
| `COSMETIC_WHOLESALE_TOKEN` | Token, if not entered in the dashboard (dashboard value wins) |
| `COSMETIC_WHOLESALE_API_BASE_URL` | Default production URL; https required. Use staging in tests |

**Rotation:** ask Cosmetic Wholesale for a new token, save it in the dashboard, test the
connection, then have the old one revoked. **Revocation:** have it revoked at Cosmetic Wholesale
(contact@cosmeticwholesale.eu), then delete the stored token. Deleting it here does not disable it.

## Operations

| Operation | Support | Call |
| --- | --- | --- |
| authenticate | yes | `GET /dropshipping/orders/rickie-connection-test` (200 or 404 = token accepted) |
| products, details, inventory, prices | yes | `GET /feeds/catalog.csv` (gzip) |
| create order | yes | `POST /dropshipping/orders`, `externalRef` = our idempotency key, payment `WALLET` |
| find order, status, tracking | yes | `GET /dropshipping/orders/{externalRef}` |
| shipping destinations and rates | yes | `GET /shipping-rates`, `GET /shipping-rates/quote` (no auth, 60 an hour) |
| cancel order | **no** | Not documented |
| webhooks | **no** | None documented: tracking is polled |

The connection test proves only that the token is accepted. It does not prove the subscription,
the wallet balance or the right to order.

## Order answers

| Answer | Platform |
| --- | --- |
| 201 created, 200 duplicate (same order) | Recorded as submitted |
| 402 `HOLD` `INSUFFICIENT_WALLET` | Recorded as submitted with a note: **do not cancel**, top up the wallet; the supplier retries |
| 400, 401, 403 `subscription_required`, 409 `insufficient_stock` | Refused, nothing recorded at the supplier |
| Anything else, timeout | UNKNOWN: reconcile by `externalRef`, never resend blindly |

Resending the same `externalRef` returns the same order, so reconciliation cannot buy twice.

## Limits to know

- The feed has EAN, title, stock, price (EUR excluding VAT), processing time, image, brand,
  category. **No ingredient list, no shade, no claims.** INCI and shades are typed in from the
  label in *Conformité cosmétique*; nothing is guessed.
- Prices are EUR: record an EUR to CAD exchange rate before import.
- **Canada and the United States are not mentioned in the documentation.** Click
  *Vérifier les destinations* with real access; import refuses a country the supplier does not list.
- No delivery date or shipping price is promised to customers from this data.

## Setup

1. Get the account approved, subscribed, and the wallet funded.
2. *Admin > Fournisseurs > Cosmetic Wholesale*: save the token, **Activer**, **Tester la connexion**.
3. **Vérifier les destinations** (Canada, États-Unis).
4. **Synchroniser**, create drafts as *Maquillage*, fill in the compliance record and documents,
   approve each market on evidence, publish.

## Testing

`backend/tests/test_makeup.py` uses a fake transport. No test calls Cosmetic Wholesale or creates
a purchase.
