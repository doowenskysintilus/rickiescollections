# Roadmap

| Phase | Content | Status |
| --- | --- | --- |
| 1 | Architecture, database schema, Docker Compose, configuration, docs | Done; MySQL and Compose run not yet verified |
| 2 | Models, repositories, auth, catalog, brands, suppliers, pricing, API | Done, except editing of existing records |
| 3 | Next.js storefront, cart, checkout, account | Storefront, cart, account done; checkout not started |
| 4 | Supplier interfaces and adapters, sync, fulfillment, tracking | Not started |
| 5 | Stripe, webhooks, order payment lifecycle, refunds | Not started |
| 6 | Admin dashboard | Not started (admin API partly exists) |
| 7 | End-to-end tests, security verification | Partial |
| 8 | Nginx, HTTPS, backups, monitoring, CI/CD | Not started |

## Requested by the owner (2026-12-11)

User management, shopping cart and article sales are done. Not yet: addresses,
password reset, email verification, promo codes.

Suggested next order: **5 before 4**, with a mock supplier. Supplier adapters wait for verified
API documentation and accounts, while the paid-order path can be built and tested now with
Stripe test keys.
