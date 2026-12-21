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

| Supplier | State | Details |
| --- | --- | --- |
| DropFragrance | Read-only adapter (catalog, prices, stock), tested with mocks; needs a key | [DropFragrance](docs/suppliers/DROPFRAGRANCE.md) |
| Others | No adapter: price file import and manual orders | [Parfums](docs/suppliers/PARFUMS.md) |

## Price files

Every supplier, with or without an API, accepts a CSV or JSON price list on its page. The recognised
column names are in `backend/app/domain/services/price_file.py`. XML is not read: no supplier offers it.

## Haircare suppliers

Wigs, lace and bundles: five suppliers are recorded, disabled and unverified, none with a public API
(manual mode). Only JAZZWIGS states delivery to Canada. See [Cheveux](docs/suppliers/CHEVEUX.md).

| Supplier | Official API documentation | Adapter |
| --- | --- | --- |
| JAZZWIGS, Dropship Beauty, Private Label Extensions, Helene Hair, Newtimes Hair | None published | Not needed: price file and manual orders ([Cheveux](docs/suppliers/CHEVEUX.md)) |
| CJdropshipping | Adapter for orders (created unpaid) and tracking, tested with mocks; needs a key | [CJdropshipping](docs/suppliers/CJDROPSHIPPING.md) |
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
