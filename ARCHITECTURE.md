# Architecture

Modular monolith: Flask API, Celery workers, MySQL 8, Redis.

```
api/            HTTP only: parse, authorize, call one service, serialize
application/    use cases (services), input DTOs, persistence contracts
domain/         pure rules: pricing, publication policy, money, states
infrastructure/ SQLAlchemy models and repositories, encryption, health probes
core/           settings, wiring (container.py), security, logging
workers/        Celery app and tasks
```

Dependencies point inward. `core/container.py` is the only place that builds concrete objects.

## Decisions

1. **Layered packages, not one package per module.** The specification sketches `modules/<name>/`.
   Code is currently grouped by layer with one file per business area, which avoids two parallel
   structures. Revisit if a module grows its own sub-layers.
2. **ORM models are the persistence entities.** Services use them through repository
   contracts. Separate domain entities with mappers would double the code for little gain now.
   Rules that matter (pricing, publication) take plain data and have no ORM dependency.
3. **One transaction per use case.** The unit of work commits on success, rolls back on error.
   Audit rows are written in the same transaction as the change.
4. **Publication is enforced, then re-checked.** A product is published only if it passes the
   policy. Revoking an authorization, deactivating a supplier or adding an unauthorized offer
   withdraws it immediately; an hourly task catches expiries.
5. **Duplicate protection lives in the database.** Unique constraints cover supplier orders,
   payments, refunds and webhook events, so a retry cannot create a second record.
6. **Statuses are VARCHAR + CHECK**, not MySQL `ENUM`.

## Technical risks

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Supplier APIs not yet verified | Fulfillment may need manual steps | Verify official docs before writing each adapter |
| Premium brands usually restrict resale | Products cannot be listed legally | Authorization gate; obtain written agreements first |
| Timeout while submitting a supplier order | Duplicate purchase | `UNKNOWN` state and reconciliation (Phase 4) |
| Supplier cost changes | Selling at a loss | Pricing alerts; automatic sync in Phase 4 |
| Sales tax in two countries | Wrong tax collected | Needs a tax service or accountant before Phase 5 goes live |
| Catalog search uses `LIKE` and per-variant queries | Slow with a large catalog | Add full-text search and eager loading before launch |
