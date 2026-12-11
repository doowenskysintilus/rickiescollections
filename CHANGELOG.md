# Changelog

## 0.8.0

- Paiement par Stripe Checkout, commandes, « Mes commandes ». Voir `docs/PAIEMENT.md`.
- Commission des vendeurs enregistrée sur les commandes payées (migration 0006).

## 0.7.0

- Plusieurs photos et vidéos par article (JPEG, PNG, WebP, MP4, WebM) envoyées depuis l'administration.
- Écrans « Produits » : créer un article, modifier la fiche et le prix, saisir le stock, mettre en vente.
- Galerie sur la fiche produit, avec lecture vidéo.
- Stock modifiable, ajout et retrait de modèles, photos réduites dans le navigateur avant l'envoi.
- Accueil : seules les catégories principales sont affichées.
- Migration 0005 : `product_images.kind`. Nouvelle variable `MEDIA_ROOT`.
- Démonstration : `python -m scripts.dev_demo --keep` conserve les produits et photos saisis.

## 0.6.0 - 2026-12-11

- Jewelry catalog, quality evidence review; unverified jewelry cannot be published (migration 0004).
- Supplier adapter interface; MYNSU adapter from its OpenAPI specification (mocked tests only).
  Branvas and Merryshine are manual until their documentation is obtained.
- Paid orders split per supplier, no automatic resubmission, reconciliation, tracking, returns.
- Dashboard screens for suppliers, supplier orders and returns; customer order tracking page.
- New permissions: run `alembic upgrade head`, `flask seed-rbac`, then `flask seed-jewelry`.

## 0.5.0 - 2026-12-11

- Sellers: open sign-up, personal sub-domain link, 30-day attribution cookie, seller space.
- One commission rate for all sellers, set by the administrator (migration 0003).
- Richer motion: page and list entrances, headline reveal, card tilt, scroll-linked strands.
- No commission is calculated yet: online payment does not exist.

## 0.4.0 - 2026-12-11

- Redesign of every storefront and dashboard screen on a shared design system.
- Mobile menu, collapsible filters, filter chips, pagination, quantity stepper.
- Confirmation before disabling an account or removing a sale.
- Loading, error and not-found screens; prices formatted for French Canada.
- Self-hosted fonts (Fontsource); GSAP for scroll reveals, CSS for the other motion.
- Browser check with Playwright (`backend/scripts/ui_check.py`).

## 0.3.0 - 2026-12-11

- Next.js storefront: home, catalog, product, brands, sign-up, sign-in, account, cart.
- Dashboard for users and article sales.
- Guest and customer carts; sale prices with start and end dates (migration 0002).
- Rate limits keyed by account; global default raised for server-side rendering.
- Local demo seed and end-to-end smoke test.

## 0.2.0 - 2026-12-10

### Added
- Database models (37 tables) and the initial Alembic migration.
- Authentication, roles and permissions, operator commands.
- Catalog, brand authorization, supplier, exchange-rate and pricing APIs.
- Publication policy with automatic withdrawal and hourly revalidation.
- Backend tests and project documentation.
- Compose services for migrations and the Celery scheduler.

### Fixed
- Ruff was scanning `.venv`; obsolete Flask type stubs broke mypy.
- The Celery worker did not listen on the configured queues.

### Security
- Flask 3.1.3 and cryptography 50.0.0 to address published advisories.

## 0.1.0

Initial Flask skeleton: configuration, health endpoints, logging, Docker files.
