# Database

MySQL 8. Schema owned by Alembic (`backend/migrations/versions/0001_initial_schema.py`).
37 tables; every monetary column is `DECIMAL(12,2)`; timestamps are UTC.

```bash
alembic upgrade head      # apply
alembic downgrade base    # remove everything
alembic check             # detect model/migration drift
```

## ER diagram (main relationships)

```mermaid
erDiagram
    users ||--o| customers : "is"
    users }o--o{ roles : user_roles
    roles }o--o{ permissions : role_permissions
    users ||--o{ revoked_tokens : has
    users ||--o{ account_tokens : has
    customers ||--o{ addresses : has
    customers ||--o{ carts : owns
    carts ||--o{ cart_items : contains
    customers ||--o{ wishlist_items : saves
    customers ||--o{ reviews : writes
    products ||--o{ reviews : receives

    brands ||--o{ products : groups
    brands ||--o{ brand_authorizations : needs
    suppliers ||--o{ brand_authorizations : holds
    categories ||--o{ categories : parent
    categories ||--o{ products : classifies
    products ||--|{ product_variants : has
    products ||--o{ product_images : shows

    suppliers ||--o{ supplier_credentials : has
    suppliers ||--o{ supplier_capabilities : declares
    suppliers ||--o{ supplier_products : lists
    supplier_products ||--o{ supplier_offers : backs
    product_variants ||--o{ supplier_offers : "sourced by"
    supplier_offers ||--o{ inventory_snapshots : history

    customers ||--o{ orders : places
    promotions ||--o{ orders : discounts
    orders ||--|{ order_items : contains
    supplier_offers ||--o{ order_items : fulfils
    orders ||--o{ supplier_orders : "split into"
    suppliers ||--o{ supplier_orders : receives
    supplier_orders ||--|{ supplier_order_items : contains
    order_items ||--o| supplier_order_items : "assigned to"
    supplier_orders ||--o{ shipments : ships
    shipments ||--o{ tracking_events : tracks
    orders ||--o{ payments : "paid by"
    payments ||--o{ refunds : reversed
    users ||--o{ notifications : receives
    users ||--o{ audit_logs : performs
```

`webhook_events` and `exchange_rates` stand alone.

## Key relationships

- **Brand and supplier are independent.** A variant has many `supplier_offers`; the brand never
  determines the supplier. Third-party brands additionally need a verified
  `brand_authorizations` row per supplier and country.
- **One customer order, several supplier orders.** `(order_id, supplier_id)` is unique and an
  order item belongs to at most one supplier order.
- **Orders are snapshots.** Prices, cost, SKU, title and shipping address are copied so later
  catalog changes never rewrite history.

## Duplicate protection

| Table | Unique key |
| --- | --- |
| orders | (customer_id, idempotency_key) |
| supplier_orders | (order_id, supplier_id); idempotency_key; (supplier_id, external_order_id) |
| payments | (provider, provider_payment_id) |
| refunds | idempotency_key; provider_refund_id |
| webhook_events | (provider, external_event_id) |

Users, addresses, brands, products, variants and suppliers are soft-deleted (`deleted_at`).
Order, payment and supplier records use `RESTRICT` so history cannot be deleted.

Migration `0002` adds per-variant sale prices and `users.auth_version`.

Promo code tables exist but **no code writes to them yet**.

## Sellers (migration 0003)

- `sellers`: one per user; `slug` is the unique, permanent sub-domain.
- `seller_programs` (migration 0025, replaces `commission_rates`): the rules of the classes, one
  version per quarter of effect; built-in defaults apply when empty.
- `seller_class_changes` (0025): append-only history; the last row is the seller's class, none
  means the first class.
- `seller_rewards` (0024, rebuilt by 0025): the gift of a seller for a quarter, one at most, with
  the figures that earned it and the seller's choice (cash or articles).
- `seller_payouts` (0026): money sent to a seller, noted by an administrator. The balance is not
  stored: commissions and cash gifts minus these rows, per currency.
- `order_items.commission_amount` (0025): commission of the article, frozen when the order is made.

## Jewelry suppliers (migration 0004)

`supplier_products` holds one row per supplier SKU (variants share `external_id`), with the claimed
material, cost, availability, images and specifications. New tables: `supplier_sync_logs`,
`jewelry_quality_documents`, `jewelry_quality_verifications`, `supplier_return_policies`,
`return_requests`. `supplier_orders` stays unique per (order, supplier) and gains `payment_url`.
`supplier_capabilities` is unused: capabilities are declared by the adapter code. No webhook route
exists because no supplier documents one.

## Parfums (migration 0010)

`fragrance_profiles` : une ligne au plus par produit, tous les faits facultatifs (`NULL` ou liste
vide : non communiqué). `product_variants` gagne `volume_ml`, `gtin`, `weight_g`, `length_mm`,
`width_mm` et `height_mm`, tous facultatifs ; poids et dimensions sont ceux du colis. `gtin` n'est pas
unique. Le pays de fabrication et les ingrédients restent dans `cosmetic_profiles`. Revenir en arrière
est refusé tant qu'un parfum existe.

## Fiches des fournisseurs (migration 0011)

`supplier_profiles` : une ligne au plus par fournisseur, avec ce qu'il publie, le statut de vérification,
la preuve et la date de la décision. Sans ligne, un fournisseur est `NOT_VERIFIED`.
`supplier_packaging_options.capability` accepte aussi `CUSTOM_BOTTLE`, `CUSTOM_CAP`, `CUSTOM_LABEL` et
`PACKAGING_STORAGE`.

## Favoris et avis (migration 0014)

`favorites` : un produit gardé par un utilisateur (`user_id`, `product_id` uniques ensemble).
`product_reviews` : une note de 1 à 5 et un commentaire par utilisateur et par produit ; `order_id`
est la commande livrée qui le prouve ; `is_visible` permet à l'équipe de masquer un avis.

## Transport des parfums (migration 0013)

`shipping_reviews` : une ligne par article fournisseur (`supplier_product_id` unique), `status`
(`SHIPPING_REVIEW_REQUIRED`, `SHIPPING_APPROVED`, `SHIPPING_RESTRICTED`, `DESTINATION_NOT_SUPPORTED`),
les faits recopiés du fournisseur (`carriers`, `countries`, `excluded_regions` en JSON), la preuve, qui
a décidé et quand. Sans ligne, l'article est « à vérifier ». `shipments.compliance_note` : avertissement
interne quand le transporteur du colis n'est pas approuvé.

## Prix et marges (migration 0012)

`categories.target_margin_percent` : marge visée, NULL = celle de la catégorie parente.
`product_variants.other_price` : prix fixe dans l'autre devise de vente, NULL = converti.
`orders.exchange_rates` (JSON, devise → taux vers celle de la commande) et `order_items.unit_shipping` :
figés au paiement pour les statistiques. NULL sur les commandes antérieures.

## Médias (migration 0005)

`product_images.kind` vaut `IMAGE` ou `VIDEO`. La base ne contient que l'adresse ; les fichiers sont dans
`MEDIA_ROOT`.

## Paramètres de la boutique (migration 0021)

`store_settings` (clé, valeur JSON, date) garde les réglages changés dans l'administration. Sans
ligne, la valeur de l'environnement s'applique. Les montants sont stockés en texte pour rester
exacts.

## Sécurité des comptes (migration 0020)

`users` gagne `failed_logins`, `locked_until`, `email_verified_at`, `totp_secret` (chiffré),
`totp_enabled_at` et `totp_last_step`. `account_tokens` garde l'empreinte SHA-256 des liens envoyés
par courriel (`reset` ou `verify`), leur expiration et leur usage ; les lignes expirées sont
supprimées chaque jour.

## Mode (migrations 0016 à 0019)

- **0016** : `fashion_profiles`, une ligne au plus par produit de mode (composition, source,
  pays d'origine, entretien, coupe, système de tailles, saisons, fermeture, compartiments, hauteur
  d'anse). Tout est facultatif : vide veut dire non communiqué. Les types de produit et les motifs de
  retour gagnent les valeurs de la mode (contrainte CHECK).
- **0017** : `size_guides`, un guide par (marque, catégorie), unique ; `rows` en JSON tel que la
  marque le publie, avec sa `source`. Aucun guide universel n'est appliqué.
- **0018** : `collections` (`COLLECTION` ou `LOOK`, `is_published`) et `collection_items`
  (unique par collection et produit, supprimés avec l'une ou l'autre).
- **0019** : `category_return_policies`, une ligne au plus par catégorie (délai, échange, vente
  finale, conditions), héritée par les sous-catégories. `return_requests` gagne
  `exchange_variant_id` (`SET NULL` si la variante est supprimée), `return_carrier`,
  `return_tracking_number`, `return_label_url` et `received_at` ; la résolution accepte
  `EXCHANGE`. Le retour en arrière est refusé tant qu'un échange est enregistré.

## Anglais et visites (migration 0022)

- `products`, `bundles` et `collections` gagnent `title_en` et `description_en`, facultatifs.
- `visits` : une ligne par jour, visiteur et page (unique), avec `views`, le site d'origine et la
  langue de la première vue. `visitor` est une empreinte à clé qui change chaque jour ; aucune
  adresse IP n'est enregistrée.

## Textes anglais obligatoires (migration 0023)

- `products.texts_en` : liste JSON texte français → texte anglais (modèles, options, notes,
  entretien, photos). Changer le français rend la traduction manquante. Un mot courant absent de la
  liste est traduit par `domain/services/english.py`.
- `categories.name_en`, `size_guides.notes_en`, `category_return_policies.conditions_en`.
