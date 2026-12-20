# Paiement (Stripe Checkout)

Le client saisit sa carte sur la page de Stripe ; aucune donnée de carte ne passe par ce site.

## Mettre la clé

Dans le tableau de bord Stripe (mode test) : Développeurs > Clés API > clé secrète `sk_test_...`.

- Démonstration locale : créer `backend/.env` avec une seule ligne `STRIPE_SECRET_KEY=sk_test_...`,
  puis `python -m scripts.dev_demo --keep`.
- Production : mettre les variables dans `.env` à la racine (jamais dans Git).

Carte de test : `4242 4242 4242 4242`, une date future, n'importe quel code. Une clé `sk_live_` est
refusée hors production.

## Webhook (obligatoire en production)

Stripe > Développeurs > Webhooks, adresse `https://<votre-domaine>/webhooks/stripe`, événements
`checkout.session.completed` et `checkout.session.expired`. Copier le secret dans
`STRIPE_WEBHOOK_SECRET`. En local, la commande est confirmée au retour du client, sans webhook.

## Règles

- Le stock est réservé à la création de la commande et rendu si le paiement n'aboutit pas.
- Une commande n'est payée que sur la parole de Stripe ; montant et devise sont comparés.
- `REQUIRES_ATTENTION` : montant différent, ou paiement reçu pour une commande annulée. À traiter
  à la main.
- Accepter un retour en remboursement rend l'argent par Stripe et réduit la commission du vendeur.
- Le client reçoit la confirmation par courriel dans les 5 minutes qui suivent le paiement (il faut
  un service SMTP et le minuteur).
- La tâche Celery `release_abandoned` libère les paniers abandonnés.

## Réglages

`SITE_URL` (retour après paiement, HTTPS en production), `SHIPPING_FLAT_CAD`, `SHIPPING_FLAT_USD`.

## Taxes

Stripe calcule les taxes quand *Administration › Paramètres* l'active, et seulement là où vous êtes
inscrit (Stripe > Taxes). Sans cela, aucune taxe n'est ajoutée.

## Vendeurs

Le site calcule ce que vous devez à chaque vendeur ; vous faites le virement, puis vous le notez dans
*Administration › Versements*.
