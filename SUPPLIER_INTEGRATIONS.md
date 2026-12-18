# Supplier integrations

**No supplier is connected.** No real API call has been made with a supplier account.

## Jewelry suppliers

| Supplier | State | Details |
| --- | --- | --- |
| MYNSU | Adapter implemented, tested with mocks; waiting for partner access | [MYNSU](docs/suppliers/MYNSU.md) |
| Branvas | Waiting for official documentation; manual mode | [Branvas](docs/suppliers/BRANVAS.md) |
| Merryshine | Waiting for partnership approval; manual mode | [Merryshine](docs/suppliers/MERRYSHINE.md) |

Common interface: `backend/app/application/interfaces/supplier_adapter.py`. An operation an adapter
does not declare raises `UnsupportedOperation`.

## Perfume suppliers

None is verified or connected. Published facts and questions: [Parfums](docs/suppliers/PARFUMS.md).

## Haircare suppliers

None is integrated; offers are entered by hand and their orders are handled in manual mode.

| Supplier | Official API documentation | Adapter |
| --- | --- | --- |
| CJdropshipping | Not yet reviewed | Not written |
| DropshipBeauty | Not yet reviewed | Not written |
| Suvita Hair | Not yet reviewed | Not written |
| Blanka | Not yet reviewed | Not written |
| Supliful | Not yet reviewed | Not written |

Before writing an adapter, record from the official documentation: authentication, catalog,
variants and inventory, order creation, cancellation, tracking, webhooks and signatures, rate
limits, shipping and packaging conditions, idempotency support, unsupported features.

## What the business owner needs to obtain

- An account and API access with each supplier to be used.
- Written reseller authorization, with territories, for each third-party brand.
- Contract terms for private label and branded packaging.
- A test or sandbox mode, or written confirmation that none exists.
