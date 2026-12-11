# MYNSU

**Status:** IMPLEMENTED, tested against mocked answers only. **Not CONFIGURED, never connected**:
no real call has been made with an account. WAITING_FOR_SUPPLIER_ACCESS (partner approval).

## Official documentation

- OpenAPI 3.1 specification (source of truth for the adapter, v1.0.0):
  <https://api.mynsujewelry.com/trade/openapi.json>
- <https://mynsujewelry.com/pages/partner-api>
- <https://mynsujewelry.com/pages/partner-program-facts>

Read on 2026-12-11. Re-check fees and terms before activating.

## Authentication

Two keys from the partner "Account & API" page: customer id `cid` and a 48-character token `tok`.
GET calls send them as query parameters, POST calls in the JSON body. The URL therefore contains
the token: the adapter never logs URLs, never puts them in errors and does not follow redirects.
Server side only.

| Setting | Meaning |
| --- | --- |
| `MYNSU_CID`, `MYNSU_TOKEN` | Keys, if not entered in the dashboard (dashboard values win) |
| `MYNSU_API_BASE_URL` | Default `https://api.mynsujewelry.com/trade`; https required |

**Rotation:** rotate on the partner page (the old token stops at once), save the new value in the
dashboard, test the connection. **Revocation:** rotate at MYNSU, then delete the stored keys.
Deleting them here does not disable them at MYNSU.

## Operations

| Operation | Support | Call |
| --- | --- | --- |
| authenticate | yes | `GET /access` (`apiOpen` must be true) |
| products, details, variants, inventory, prices | yes | `GET /catalog`; variants share the handle `h` |
| create order | yes | `POST /checkout` |
| find order by reference | yes | `GET /orders`, `partnerRef` |
| order status, tracking | yes | `GET /orders/{name}` |
| cancel order | **no** | Not in the API: cancel an unpaid payment link in the portal |
| webhooks | **no** | None documented: tracking is polled every 30 minutes |

`GET /quote` and `GET /rate-card` exist but are not used yet: shipping cost is typed in at import.

## Limits to know

- **An order is not paid by the API.** `/checkout` creates it and returns a payment link; someone
  must open *Admin > Commandes* and pay it. Nothing ships before that.
- Orders at partner price are final sale.
- Each `/checkout` call creates a new order; there is no idempotency key. After an ambiguous
  answer the platform reconciles by reference and never resends on its own.
- `GET /orders` returns at most 50 payment links and 50 orders. Beyond that, absence cannot be
  proven and the order stays UNKNOWN until checked by hand.
- 40 calls a minute per account; tracking is limited to 15 orders per run.
- The catalog gives **no image, no description, no stock quantity** (only in/out of stock on the
  price list date) and only a short metal tag. You add images; you choose the sellable quantity.
- Prices are USD.
- Plain packaging only (the custom box option is not implemented).
- API test: 7 days, 5 unpaid orders at most. Production: Partner API Connect Pass, listed at
  USD 99.99 a year on 2026-12-11.

## Returns (partner terms)

Faulty, wrong or transit damage: report within 3 days of delivery. Lost parcel: within 30 days of
shipment. Wrong size exchange: within 15 days. No change of mind. Seeded by `flask seed-jewelry`.

## Setup

1. Get the partner account approved; start the 7-day API test.
2. *Admin > Fournisseurs > MYNSU*: save `cid` and `tok`, then **Activer**.
3. **Tester la connexion**. Only a success shows "Connexion vérifiée".
4. **Synchroniser**, create drafts, review quality evidence, publish.

## Testing

`backend/tests/test_suppliers.py` uses a fake transport built from the specification's examples.
No test calls MYNSU or creates a purchase.

## Open questions for MYNSU

- Is there a test mode that creates no real order?
- Can product images and descriptions be obtained through the API or a data file, and may we use them?
- Material proof per SKU: 925 certificates, nickel-release and lead/cadmium reports?
- Does `/checkout` refuse a repeated `ref`?
