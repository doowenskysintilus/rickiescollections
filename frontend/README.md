# Frontend

The Next.js App Router storefront and administration application will be implemented in Phase 3. The backend is API-first and does not require frontend placeholders to run.

Planned source boundaries:

- `app/(store)`, `app/(account)`, and `app/(admin)` for route groups.
- `components` for accessible, business-logic-free presentation components.
- `features` for business-facing UI orchestration.
- `services` for typed API clients and `schemas` for Zod boundary validation.
- `hooks` for TanStack Query integration.

No mock catalog, checkout, payment, or fulfillment data will be introduced as production functionality.
