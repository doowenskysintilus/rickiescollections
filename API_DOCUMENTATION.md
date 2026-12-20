# API

Base path `/api/v1`. JSON. Machine-readable description: `GET /openapi.json`.

Errors use `application/problem+json` with `code`, `detail`, `request_id`
(401, 403, 404, 409 conflict or blocked publication, 422 invalid input).

Authentication: `Authorization: Bearer <access_token>`. Access tokens last 15 minutes, refresh
tokens 30 days and work once.

## Public

| Method and path | Purpose |
| --- | --- |
| GET `/health/live`, `/health/ready` | Health |
| POST `/auth/register` | `email, password (12+), first_name, last_name` |
| POST `/auth/guest` | `email`; a session to buy without an account. 409 `guest_known` when the address already has a password, an order or saved data; sent with a guest's token, corrects the address |
| POST `/auth/login` | `email, password`, `code` when two-step sign-in is on (else `mfa_code_required`) |
| POST `/auth/password/forgot` | `email`; always 202 |
| POST `/auth/password/reset` | `token, new_password (12+)`; ends every session |
| POST `/auth/email/verify` | `token` |
| POST `/auth/email/resend` | Signed in; new confirmation link |
| POST `/auth/mfa/setup` | Signed in; `secret, uri, qr` (PNG data URI) |
| POST `/auth/mfa/enable` | Signed in; `code`; ends every session |
| POST `/auth/mfa/disable` | Signed in; `password, code`; refused to staff when mandatory |
| POST `/auth/refresh` | Send the refresh token; returns a new pair |
| POST `/auth/logout` | Revokes the token sent; call for access and refresh |
| GET `/auth/me` | Current user, roles, permissions, `email_verified`, `mfa_enabled`, `mfa_missing`, `guest` |
| GET `/products` | `q, brand, category, type, texture, length, color, on_sale, currency, min_price, max_price, sort (recent, price_asc, price_desc, popular), page, page_size`; perfumes: `audience, family, concentration, intensity, occasion, season, note, volume`; fashion: `gender` (stated, else filed under the gender's categories), `size` (variant size or shoe size, case-insensitive), `material` (stated composition) |
| GET `/products/{slug}/similar` | `currency`; up to 4 products |
| GET `/products/{slug}/reviews` | Visible reviews, average; `can_review` and `mine` when signed in |
| GET `/products/{slug}` | `currency` |
| GET `/brands`, `/categories` | Lists |

## Admin (`/admin`, permission required)

| Method and path | Permission |
| --- | --- |
| POST `/brands`, `/categories`, `/products`; GET `/products/{id}` | catalog.write |
| POST `/products/{id}/publish`, `/archive` | catalog.publish |
| POST `/brands/{id}/authorizations`; PATCH `/authorizations/{id}` | brands.authorize |
| GET, POST `/suppliers`; PATCH `/suppliers/{id}`; POST `/variants/{id}/offers` | suppliers.manage |
| PUT `/suppliers/{id}/credentials` | suppliers.credentials |
| POST `/exchange-rates`, `/pricing/quote`; GET `/pricing/alerts` | pricing.manage |
| GET `/exchange-rates`; PUT `/exchange-rates/cad` `{usd, eur?, confirmed?}`; POST `/exchange-rates/refresh` | pricing.manage |
| GET `/products/<id>/shipping`; PUT `/supplier-products/<id>/shipping` `{status, transport_class, contains_alcohol, safety_sheet, air_allowed, carriers, carrier_restrictions, countries, excluded_regions, packaging, documents, customs_restrictions, evidence}` (422 `shipping_review_incomplete`) | suppliers.manage |
| GET `/pricing/categories`; PUT `/categories/{id}/margin` `{percent \| null}` | pricing.manage |
| GET `/pricing/suggestions`; POST `/pricing/apply` `{prices: [{variant_id, price}]}` | pricing.manage |

Roles: `admin` (all), `catalog_manager` (catalog.write, catalog.publish, pricing.manage).

## Account and cart

| Method and path | Purpose |
| --- | --- |
| GET, PUT `/account/profile` | Own profile (signed in) |
| POST `/account/password` | `current_password, new_password`; signs out all sessions |
| GET `/account/favorites?currency=`; PUT, DELETE `/account/favorites/{product_id}` | Own favorites |
| PUT `/products/{slug}/reviews/mine` | `rating (1-5), comment`; 403 `review_not_verified` without a delivered order |
| GET `/cart?currency=` | Cart for the `X-Cart-Token` header or the signed-in customer |
| POST `/cart/items` | `variant_id, quantity`; creates the cart and returns its `token` |
| POST `/cart/items/batch` | `variant_ids` (12 at most, each once), one of each; all are added or none (a look) |
| PUT `/cart/items/{variant_id}` | `quantity` (0 removes), 20 per line at most |

## Collections and looks

| Method and path | Purpose or permission |
| --- | --- |
| GET `/collections?kind=COLLECTION\|LOOK&currency=` | Published collections with at least one published product |
| GET `/collections/{slug}?currency=` | Its published products, in order, each with its `label` (role in a look) |
| GET, POST `/admin/collections`; GET, PUT, DELETE `/admin/collections/{id}` | catalog.write; body `kind, title, slug, description, image_url, items: [{product_id, label}]` (a look: 12 at most) |
| PUT `/admin/collections/{id}/status` `{active}` | catalog.publish; 409 `collection_empty` without a published product |

A look is a selection, not a bundle: each piece keeps its price, stock and supplier and goes
through the cart and the multi-supplier checkout like any article. A discounted look is a virtual
bundle (`/admin/bundles`).

## Admin: users and sales

| Method and path | Permission |
| --- | --- |
| GET `/admin/users?q=`; PATCH `/admin/users/{id}` (`is_active, roles`) | users.manage |
| GET `/admin/articles`; PUT, DELETE `/admin/variants/{id}/sale` | pricing.manage |
| GET `/admin/reviews`; PUT `/admin/reviews/{id}/visibility` `{visible}` | catalog.write |
| GET `/admin/stats/fragrance?start=&end=&currency=` | orders.manage |
| GET `/admin/stats/fashion?start=&end=&currency=` (counts, unavailable variants, sales, products, brands, categories, countries, suppliers, return reasons) | orders.manage |

Catalog variants carry `price` (what is paid now) and `compare_at_price` (set during a sale).
`GET /products?on_sale=true` lists sale items.

## Sellers

| Method and path | Access |
|---|---|
| `GET`, `POST /api/v1/account/seller` (`earnings` per currency: `commission, gifts, paid, left`; `payouts`) | signed-in user |
| `GET /api/v1/sellers/{slug}` | public (name only, active sellers) |
| `GET /api/v1/admin/sellers` | `sellers.manage` |
| `PATCH /api/v1/admin/sellers/{id}` | `sellers.manage` |
| `PUT /api/v1/admin/sellers/{id}/class` (`class_key`, `note`) | `sellers.manage` |
| `GET /api/v1/seller-classes` | public |
| `GET`, `PUT /api/v1/admin/seller-classes` (all the rules; applies from the next quarter) | `sellers.manage` |
| `GET /api/v1/admin/rewards?period=2026-07-01` | `sellers.manage` |
| `POST /api/v1/admin/rewards` (`seller_id`, `period`; the amount is computed) | `sellers.manage` |
| `GET`, `POST /api/v1/account/seller/rewards/{id}` (`variant_ids`; empty means cash) | the seller |
| `PATCH` (`delivered`), `DELETE /api/v1/admin/rewards/{id}` (409 `reward_paid` once paid out) | `sellers.manage` |
| `GET /api/v1/admin/payouts` (what each seller is owed) | `sellers.manage` |
| `POST /api/v1/admin/sellers/{id}/payouts` (`amount, currency, paid_on, reference`; at most what is left) | `sellers.manage` |
| `DELETE /api/v1/admin/payouts/{id}` (typing mistake) | `sellers.manage` |

## Jewelry suppliers and fulfillment

| Method and path (under `/api/v1`) | Permission |
| --- | --- |
| `GET /admin/supplier-dashboard`, `GET /admin/suppliers/{id}/status` | suppliers.manage |
| `POST /admin/suppliers/{id}/test-connection`, `/sync` | suppliers.manage |
| `GET, POST /admin/suppliers/{id}/products` (POST: manual items) | suppliers.manage |
| `POST /admin/suppliers/{id}/file` (multipart: `file`, `currency`, `complete`) | suppliers.manage |
| `PUT /admin/suppliers/{id}/return-policy` | suppliers.manage |
| `PUT /admin/suppliers/{id}/profile` (replaces what the supplier states) | suppliers.manage |
| `PUT /admin/suppliers/{id}/review` (`status, evidence`; an approval needs evidence) | suppliers.manage |
| `GET /admin/brands`; `PATCH /admin/brands/{id}` (`brand_type`) | brands.authorize |
| `POST /admin/suppliers/{id}/imports` (draft product) | catalog.write |
| `DELETE /admin/suppliers/{id}/credentials` | suppliers.credentials |
| `POST /admin/supplier-products/{id}/documents`, `PUT .../verification` | quality.verify |
| `GET /admin/supplier-orders`; `POST /admin/orders/{id}/dispatch` | orders.manage |
| `POST /admin/supplier-orders/{id}/retry, reconcile, submission, tracking, cancel` | orders.manage |
| `GET /admin/returns`; `PATCH /admin/returns/{id}`; `PUT /admin/returns/{id}/parcel` | orders.manage |
| `GET /admin/return-policies`; `PUT`, `DELETE /admin/categories/{id}/return-policy` | catalog.write |
| `GET /account/orders/{number}`; `POST /account/orders/{number}/returns` | signed-in owner |

Returns. `POST .../returns` takes `exchange_variant_id` (optional): another active size or colour of
the same product (422 `invalid_exchange` otherwise, 409 `exchange_not_offered` when the category does
not exchange). The shop's return terms of the item's category (or the closest category above) refuse
a size, colour or change-of-mind request with 409 `final_sale`, `no_return_for_reason` or
`return_window_over`; a fault (defect, damage, wrong item, loss) is never refused by them. Each item
of `GET /account/orders/{number}` has `exchange_options` and `return` (`resolution`, `exchange_for`,
`carrier`, `tracking_number`, `label_url`, `received_at`). `PATCH /admin/returns/{id}` accepts the
resolution `EXCHANGE` only when the customer asked for a size or colour; the exchange is ordered by
hand. `PUT .../parcel` (`carrier`, `tracking_number`, `label_url` (http or https), `received`) is
refused with 409 `not_approved` before the return is accepted. Return terms: `return_days` (0 to 365,
null: no return for those reasons), `exchange_allowed`, `final_sale`, `conditions`; product pages
show them as `return_policy`.

`POST /admin/pricing/quote` also takes `duty_rate` (0 to below 1, applied to the goods and shipping),
`import_fees` and `advertising` (per article, selling currency), and answers `customs` and
`advertising`. Customs count in the landed cost, so in the gross margin; advertising is a variable cost
taken before the contribution margin.

The price file is CSV or JSON, 5 MB and 20,000 rows at most. The answer is 200 with `items`, `created`,
`offers_updated` and `withdrawn_product_ids`, or with `error_count` and `errors` (`line, code, value`, the
first 50): one refused line and nothing is saved. A file that cannot be read at all answers 422 with
`file_empty`, `file_too_long`, `file_unreadable` or `columns_missing`.

## Produits et médias

Permission `catalog.write`.

- `GET /api/v1/admin/products` : liste.
- `PATCH /api/v1/admin/products/{id}` : `title`, `description`.
- `PUT /api/v1/admin/products/{id}/fragrance` : remplace la fiche d'un parfum ; `audience`,
  `concentration`, `family`, `intensity`, `top_notes`, `heart_notes`, `base_notes`, `occasions`,
  `seasons`, tous facultatifs. 409 `not_a_fragrance` pour un autre type de produit.
- `PATCH /api/v1/admin/variants/{id}` : `name`, `price`, et au choix `volume_ml`, `gtin`, `weight_g`,
  `length_mm`, `width_mm`, `height_mm`. Absent : inchangé ; `null` : effacé.
- `POST /api/v1/admin/products/{id}/media` : multipart, champs `file` et `alt_text`. Le type est lu dans le
  contenu : JPEG, PNG, WebP (8 Mo), MP4, WebM (50 Mo), 20 fichiers par produit.
- `DELETE /api/v1/admin/products/{id}/media/{media_id}`
- `PUT /api/v1/admin/products/{id}/media/{media_id}/first`
- `GET /api/v1/media/{nom}` : public, accepte `Range`.
- `POST /api/v1/admin/products/{id}/variants` : `sku`, `name`, `price`, `currency`.
- `DELETE /api/v1/admin/variants/{id}` : le dernier modèle ne peut pas être retiré.
- `PATCH /api/v1/admin/offers/{id}` (`suppliers.manage`) : `stock_quantity` ; refusé pour un stock
  synchronisé (MYNSU).

Les réponses publiques d'un produit séparent `images` et `videos`.

## Adresses, suppression du compte et visites

- `GET /api/v1/account/addresses`, `POST /api/v1/account/addresses`,
  `DELETE /api/v1/account/addresses/{id}` : les adresses du client connecté, la dernière utilisée
  en premier.
- `POST /api/v1/account/delete` : `password`, et `code` avec la connexion en deux étapes. 403
  `wrong_password` ; 409 `account_staff`, `account_in_use` ou `account_seller`.
- `POST /api/v1/visits` : public, `path`, `referrer`, `language`. Les robots ne sont pas comptés.
- `GET /api/v1/admin/stats/visits` : visiteurs, pages vues, pages, sites d'origine et langues.

Les textes anglais accompagnent le français sous le même nom suivi de `_en`.

- `PUT /api/v1/admin/products/{id}/english` (`catalog.write`) : `texts` (texte français → texte
  anglais, remplace la liste) et `category` (nom anglais d'une catégorie créée par la boutique).
  La publication répond 409 `publication_blocked` tant qu'un texte manque dans une langue.
