# Deployment

Hosted setup (Render, Vercel, TiDB, Cloudflare), backups, restore and monitoring:
[docs/DEPLOIEMENT-RENDER.md](docs/DEPLOIEMENT-RENDER.md). Never tried on the real services yet.

For your own server: `backend/Dockerfile` has a `production` target (Gunicorn, non-root), and
`docker-compose.yml` is for local development only.

Production settings enforced at startup: `APP_DEBUG=false`, `COOKIE_SECURE=true`, HTTPS-only
`CORS_ORIGINS`, `PROXY_FIX_ENABLED=true`.

Release order: back up the database (`flask backup FILE`), run `alembic upgrade head`, run `flask seed-rbac`, start
API, worker and a **single** Celery beat instance.

## Seller links

Each seller is reached at `<slug>.<STORE_DOMAIN>`. Set `STORE_DOMAIN` for the Next.js server
(for example `example.com`), add a wildcard DNS record `*.example.com` and a wildcard TLS
certificate, and keep the original `Host` header through the reverse proxy.

On an existing installation run `alembic upgrade head`, then `flask seed-rbac` so that
administrators get the `sellers.manage` permission.

### Fournisseurs de cheveux (0.42.0)

Aucune migration. Lancez `flask seed-hair`, puis `seed-jewelry`, `seed-makeup`, `seed-fragrance` et
`seed-fashion` : ils complètent les fiches des fournisseurs sans remplacer ce qui a été saisi.

### Versements, achat sans compte, sauvegardes (0.41.0)

Sauvegardez la base, lancez `alembic upgrade head` (0026), publiez l'API et le site ensemble et
redéployez le minuteur Cloudflare (tâches `remind-admins` et `back-up-database`). Au premier passage
dans *Administration › Versements*, notez ce que vous avez déjà versé aux vendeurs : sinon le solde
compte toutes leurs commissions depuis le début.

### Classes des vendeurs (0.40.0)

Sauvegardez la base, lancez `alembic upgrade head` (0025) et publiez l'API et le site ensemble. La
commission unique disparaît : tous les vendeurs commencent dans la première classe (5 %), puis la
vérification de la nuit les fait monter selon leur trimestre. La tâche quotidienne `review-sellers`
(Celery, ou le minuteur Cloudflare à redéployer) est indispensable : elle fait monter et descendre
les classes, envoie les avertissements et verse en argent les cadeaux sans choix après 30 jours.

## Sécurité des comptes

Après la mise à jour : `alembic upgrade head` (0020). Publiez l'API et le site ensemble.

- **Administrateurs** : en production, chaque compte de l'équipe doit activer la connexion en deux
  étapes. Au premier accès à l'administration, le site ouvre la page d'activation (il faut une
  application d'authentification). `ADMIN_MFA_REQUIRED=false` lève l'obligation, `true` l'impose
  aussi en développement.
- **Téléphone perdu** : `flask reset-mfa --email vous@exemple.com`, puis activez-la de nouveau.
- **Courriels** : les liens de mot de passe et de confirmation partent par SMTP (`SMTP_HOST`…).
  Sans SMTP, personne ne peut réinitialiser son mot de passe.
- **Changer la clé de chiffrement** : mettez la nouvelle clé dans `CREDENTIAL_ENCRYPTION_KEY` et
  l'ancienne dans `CREDENTIAL_ENCRYPTION_KEYS_OLD`, redémarrez, lancez `flask rotate-credentials`,
  puis videz `CREDENTIAL_ENCRYPTION_KEYS_OLD`.
- **Ménage quotidien** : tâche `purge-tokens` (Celery, ou le minuteur Cloudflare à redéployer).

## Paramètres de la boutique

Après la mise à jour : `alembic upgrade head` (0021), puis `flask seed-rbac` pour que les
administrateurs reçoivent la permission `settings.manage`.

Les frais de paiement, la marge minimale, les forfaits de livraison, les taxes Stripe, la source
des taux et les moyens de paiement se règlent dans *Administration › Paramètres*. Les variables
`PAYMENT_FEE_*`, `MIN_MARGIN_RATE`, `SHIPPING_FLAT_*`, `STRIPE_AUTOMATIC_TAX` et
`EXCHANGE_RATE_SOURCE` ne servent plus que de valeurs de départ. Un changement atteint chaque
processus en 30 secondes au plus. Les clés secrètes et les réglages de sécurité restent dans
l'environnement. Activez chaque moyen de paiement coché dans le tableau de bord Stripe.

## Jewelry suppliers

After upgrading: `alembic upgrade head`, `flask seed-rbac`, `flask seed-jewelry`. The Celery worker
and beat must run: they send paid orders (every 5 minutes), read tracking (30 minutes) and
synchronise catalogs (daily). Supplier keys go in `.env` or the dashboard, never in Git. Keep
`CREDENTIAL_ENCRYPTION_KEY` stable and backed up, or stored keys become unreadable.

## Makeup suppliers

After upgrading: `alembic upgrade head` (0008), then `flask seed-packaging` (advertised packaging,
nothing confirmed: see `docs/suppliers/PACKAGING.md`) and `flask seed-makeup` (categories and the
three suppliers, all disabled). Set `COSMETIC_WHOLESALE_TOKEN` only once the account is approved,
subscribed and its wallet funded. Cosmetic Wholesale bills in EUR: record an EUR to CAD exchange
rate first. See `docs/suppliers/COSMETIC_WHOLESALE.md`.

## Mode

Après la mise à jour : `alembic upgrade head` (0016). `flask seed-fashion` ajoute la catégorie « Mode »
et ses 120 sous-catégories (femme, homme, unisexe, enfant, chaussures, sacs, accessoires). Il ne crée
aucun article. La migration 0017 ajoute les guides des tailles, à saisir marque par marque dans
*Admin > Guides des tailles*. La migration 0018 ajoute les collections et les looks ; relancer
`flask seed-fashion` crée ensuite les 15 collections (Casual à Automne), vides et en brouillon :
elles restent invisibles en boutique tant qu'aucun article publié n'y est mis et qu'elles ne sont
pas publiées dans *Admin > Collections*. La migration 0019 ajoute les échanges, le colis retour et les
conditions de retour par catégorie : aucune n'est créée, fixez-les dans *Admin > Conditions de retour*
avant d'ouvrir la vente de mode (sans elles, chaque demande est décidée au cas par cas).

## Parfums

Après la mise à jour : `alembic upgrade head` (0011). `flask seed-fragrance` ajoute les catégories et six
fournisseurs désactivés et non vérifiés (`docs/suppliers/PARFUMS.md`) ;
« Parfums » apparaît alors sur l'accueil : attendez d'avoir des parfums à vendre. Un parfum ne se publie
qu'après l'approbation de son transport (section *Transport* de sa fiche, depuis la version 0.18.0 et la
migration 0013).

Sur une installation existante, ouvrez ensuite *Admin > Marques* : avant la version 0.15.0, une marque
créée depuis « Nouveau produit » était enregistrée comme la nôtre. Corrigez le type de celles qui
appartiennent à un tiers.

## Prix et taux de change

Après la mise à jour : `alembic upgrade head` (0014 depuis la version 0.20.0). Saisissez les taux dans *Admin > Prix*, ou mettez
`EXCHANGE_RATE_SOURCE=bank_of_canada` pour les relire chaque jour (taux moyen indicatif, sans clé ; la
banque ou Stripe convertit au sien). Vérifiez `PAYMENT_FEE_RATE` et `PAYMENT_FEE_FIXED` : ils servent au
calculateur et aux statistiques.

## Photos et vidéos

- Recherche par photo : après `alembic upgrade head` (0009), lancez `flask index-photos` jusqu'à « 0 »,
  ou laissez la tâche horaire `index-photos` préparer les photos existantes. Le modèle ajoute environ
  130 Mo de mémoire par processus.
- `MEDIA_ROOT` (défaut `data/media`) doit être un volume persistant, sauvegardé avec la base de données.
- Un proxy placé devant le site doit accepter des requêtes de 55 Mo (`client_max_body_size 55m` avec Nginx).
- Avec plusieurs serveurs API, ce dossier doit être partagé.

## Anglais, référencement et visites

Après la mise à jour : `alembic upgrade head` (0022 et 0023). Publiez l'API et le site ensemble.

**Avant de publier** : complétez l'anglais des articles en vente, sinon ils quittent la boutique au
contrôle automatique, chaque heure (état « À vérifier »).

- `STORE_DOMAIN` sert aussi aux adresses du plan du site, des données produit et des images de
  partage : il doit être le vrai domaine public.
- Sans la même `STOREFRONT_KEY` des deux côtés, tous les visiteurs semblent venir du serveur du
  site : le nombre de visiteurs est alors faux.
- Une fois en ligne, déclarez `https://VOTRE-DOMAINE/sitemap.xml` dans Google Search Console.
