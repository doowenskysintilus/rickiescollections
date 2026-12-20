# Déploiement : Render (API), Vercel (site), TiDB Cloud, Cloudflare

Ce guide décrit la mise en ligne sur des offres gratuites. **Rien de ce qui suit n'a été testé sur
les vrais services** : le code a été vérifié en local (tests, SQLite), pas contre TiDB, R2, Render
ni Vercel. Faites un premier déploiement d'essai avant d'annoncer le site.

```
Visiteur ─► Vercel (site Next.js) ─► Render (API Flask) ─► TiDB Cloud (base MySQL)
                                          ├─► Cloudflare R2 (photos et vidéos)
Cloudflare Worker (minuterie) ──────────► Render (tâches planifiées)
```

## Limites de l'offre gratuite à connaître

| Sujet | Conséquence |
| --- | --- |
| Render gratuit | L'API s'endort après 15 min sans visite : la première requête attend environ une minute. |
| Render gratuit | 512 Mo de mémoire : l'API tourne dans un seul processus, car la recherche par photo en demande environ 130 Mo. |
| Pas de Redis ni de worker | Les limites de débit sont comptées en mémoire. Les tâches planifiées passent par le Worker Cloudflare (étape 5). |
| Vercel « Hobby » | L'offre gratuite est réservée à un usage **non commercial**. Une boutique qui vend relève de l'offre payante : vérifiez les conditions de Vercel. |
| Vercel : taille des envois | Les fonctions Vercel refusent les requêtes de plus de 4,5 Mo. Les photos sont réduites dans le navigateur (quelques centaines de Ko) et passent ; **les vidéos de produit (jusqu'à 50 Mo) ne passeront pas** par l'administration hébergée sur Vercel. |
| Liens vendeurs (`nom.votre-domaine`) | Ils demandent un domaine à joker (`*.votre-domaine`). Vercel n'accepte les jokers que si le domaine utilise **ses** serveurs de noms, ce qui empêche de gérer le DNS chez Cloudflare. Voir l'étape 6. |
| TiDB Cloud gratuit | Quota limité de stockage et de requêtes ; la base se met en veille si elle n'est pas utilisée. |

## 1. TiDB Cloud (base de données)

1. Créez un cluster gratuit (Starter / Serverless) et une base, par exemple `rickie`.
2. Dans « Connect », choisissez le connecteur **PyMySQL** et notez l'hôte, le port (4000), l'utilisateur
   et le mot de passe.
3. Forme de l'adresse : `mysql+pymysql://UTILISATEUR:MOT_DE_PASSE@HOTE:4000/rickie`
   (si le mot de passe contient `@`, `:` ou `/`, encodez-les : `%40`, `%3A`, `%2F`).
4. La connexion est chiffrée et vérifiée : `DATABASE_SSL_CA=/etc/ssl/certs/ca-certificates.crt`
   (déjà dans [render.yaml](../render.yaml)).
5. Les migrations s'appliquent au démarrage de l'API. **Surveillez le premier déploiement** : si
   TiDB refuse une instruction d'une migration, le journal Render l'indiquera.

## 2. Cloudflare R2 (photos et vidéos)

Sur Render, le disque est effacé à chaque déploiement : les fichiers envoyés doivent donc être ailleurs.

1. Créez un bucket R2, par exemple `rickie-media`.
2. Rendez-le lisible publiquement : soit l'adresse `r2.dev` du bucket (pour essayer), soit un
   domaine à vous (recommandé, par exemple `media.votre-domaine`). Notez cette adresse `https://…`.
3. Créez un jeton d'API R2 avec le droit « Object Read & Write » limité à ce bucket. Notez l'identifiant
   d'accès, la clé secrète et l'identifiant de compte.
4. Variables à donner à Render : `R2_ACCOUNT_ID`, `R2_BUCKET`, `R2_ACCESS_KEY_ID`,
   `R2_SECRET_ACCESS_KEY`, `R2_PUBLIC_URL` (sans `/` final).

Les adresses `/media/…` du site continuent de fonctionner : l'API redirige vers R2.

**Sauvegardes** : créez un second bucket, par exemple `rickie-sauvegardes`, **sans accès public**, et
donnez au même jeton le droit d'y écrire. Mettez son nom dans `R2_BACKUP_BUCKET`. Chaque nuit, une
copie chiffrée de la base y est rangée (`database/AAAA-MM-JJ.bak`) et gardée 30 jours. Les photos n'en
font pas partie. Voir « Restaurer une sauvegarde » plus bas.

## 3. Render (API)

1. Dans Render : New → Blueprint, choisissez le dépôt GitHub. Le fichier [render.yaml](../render.yaml)
   crée le service `rickie-api`.
2. Renseignez les variables « à saisir » :
   - `CREDENTIAL_ENCRYPTION_KEY` : générez-la avec
     `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
     **Conservez-la** : sans elle, les identifiants fournisseurs
     et **toutes les sauvegardes** sont illisibles. Gardez-en une copie hors de Render.
   - `DATABASE_URL` : étape 1. Variables R2 : étape 2.
   - `SITE_URL` : adresse publique du site, en `https://`.
   - `CORS_ORIGINS` : la même adresse (sans `/` final).
   - `TRUSTED_HOSTS` : le nom d'hôte de l'API, par exemple `rickie-api.onrender.com`.
   - `STRIPE_SECRET_KEY` et `STRIPE_WEBHOOK_SECRET` : plus tard, voir [PAIEMENT.md](PAIEMENT.md).
   - Courriels (confirmation de commande, mot de passe, colis, liste du matin) : `SMTP_HOST`, `SMTP_USERNAME`,
     `SMTP_PASSWORD` et `MAIL_FROM` (l'adresse d'envoi, sur un domaine vérifié chez le service).
     Tout service SMTP convient (Resend, Brevo, SendGrid, Mailgun…). Le plan gratuit de Render peut
     bloquer les ports 25, 465 et 587 : gardez `SMTP_PORT=2587` (Resend) ou mettez `2525`
     (SendGrid, Mailgun), selon ce que le service accepte. Sans `SMTP_HOST`, aucun courriel ne part
     et les messages attendent dans la base. Une fois le service configuré, ils partent en
     5 minutes environ, sauf ceux de plus de 7 jours.
3. `SECRET_KEY`, `JWT_SECRET_KEY` et `CRON_TOKEN` sont générés par Render. Lisez `CRON_TOKEN` dans le
   tableau de bord, il sert à l'étape 5.
4. Vérifiez : `https://VOTRE-API.onrender.com/api/v1/health/live` répond.
5. Créez le premier administrateur (cette commande crée aussi les rôles et droits). Le « Shell » de
   Render est payant : lancez-la depuis votre poste, dans `backend/`, avec les mêmes variables que
   l'API (au minimum `DATABASE_URL`, `DATABASE_SSL_CA` adapté à votre système, `SECRET_KEY`,
   `JWT_SECRET_KEY`, `CREDENTIAL_ENCRYPTION_KEY`) :
   `python -m flask --app app.main:create_app create-admin --email vous@exemple.com`
   Ajoutez ensuite les catégories de bijoux avec `seed-jewelry` si vous les voulez.

## 4. Vercel (site)

1. Importez le dépôt. **Root Directory** : `frontend`.
2. Variables d'environnement :
   - `API_URL` = `https://VOTRE-API.onrender.com/api/v1`
   - `STORE_DOMAIN` = votre domaine, sans `https://` (exemple : `votre-domaine.com`)
   - `COOKIE_SECURE` = `true`
   - `STOREFRONT_KEY` = la même valeur que `STOREFRONT_KEY` sur Render (32 caractères ou plus,
     tirés au hasard). Elle permet de limiter chaque visiteur séparément. Ne la montrez à personne.
3. Sans ces variables, le serveur refuse de démarrer en production (voulu).

## 5. Tâches planifiées (Cloudflare Worker)

Sans worker, rien ne libère les paiements abandonnés, n'envoie les commandes payées aux
fournisseurs ni ne met à jour le suivi. Le Worker de [deploy/cloudflare-cron/](../deploy/cloudflare-cron/)
appelle l'API à intervalles réguliers :

| Fréquence | Tâche |
| --- | --- |
| 5 min | commandes payées envoyées aux fournisseurs ; courriels en attente ; paiements abandonnés libérés |
| 30 min | suivi des colis |
| 1 h | revalidation des publications (autorisations de marque expirées) ; photos préparées pour la recherche |
| 1 j, 6 h UTC | catalogues fournisseurs ; taux de change (si `EXCHANGE_RATE_SOURCE=bank_of_canada`) ; ménage ; classes des vendeurs ; sauvegarde de la base |
| 1 j, 11 h UTC | courriel « à traiter » aux administrateurs, s'il y a quelque chose |

Cinq horaires : c'est le maximum du plan gratuit de Cloudflare.

```
cd deploy/cloudflare-cron
# modifiez API_URL dans wrangler.toml
npx wrangler deploy
npx wrangler secret put CRON_TOKEN     # collez la valeur lue dans Render
```

Le même `CRON_TOKEN` doit être sur l'API et sur le Worker. Pour le changer : nouvelle valeur dans
Render, puis `wrangler secret put` à nouveau. La sécurité repose sur ce secret : ne le mettez jamais
dans Git.

## 6. Domaine et DNS

- **Sans liens vendeurs** : mettez le domaine dans Vercel, et créez chez Cloudflare les
  enregistrements que Vercel indique. Le site marche, mais l'adresse personnelle d'un vendeur
  (`nadia.votre-domaine`) n'ouvre rien.
- **Avec liens vendeurs** : il faut un domaine à joker. Chez Vercel, cela impose ses serveurs de
  noms pour ce domaine (vérifiez dans la documentation de Vercel avant d'acheter ou de déplacer le
  domaine). Cloudflare reste utilisable pour R2 et le Worker, mais plus pour le DNS de ce domaine.
  Autre voie : héberger le site sur Render au lieu de Vercel et garder le DNS chez Cloudflare ;
  le joker est alors à vérifier côté Render.
- Stripe : l'adresse du webhook est `https://votre-domaine/webhooks/stripe`.

## 7. Avant d'ouvrir au public

- Compléter [company.ts](../frontend/src/lib/company.ts) et faire valider les textes juridiques.
- Remplacer les articles fictifs : ne pas importer `backend/data/` en ligne.
- Surveiller le site : un service gratuit (UptimeRobot, Better Stack…) qui appelle toutes les 5 minutes
  `https://VOTRE-API.onrender.com/api/v1/health/ready` et vous écrit en cas de panne. Cette adresse
  vérifie aussi la base, et les appels empêchent l'API gratuite de s'endormir.
- Restaurer une sauvegarde une fois, dans une base d'essai : une copie jamais relue n'est pas sûre.
- Essayer un achat avec une clé Stripe **de test** avant la clé réelle.
- Changer les mots de passe de démonstration : ils n'existent que sur votre poste.

## Restaurer une sauvegarde

Depuis votre poste, dans `backend/`, avec les variables de l'API (dont la **même**
`CREDENTIAL_ENCRYPTION_KEY`) et `DATABASE_URL` vers une base **neuve et vide** :

1. Téléchargez le fichier `.bak` voulu depuis le bucket.
2. `python -m alembic upgrade head`, avec la version du code qui a fait la copie.
3. `python -m flask --app app.main:create_app restore CHEMIN_DU_FICHIER.bak`
4. Mettez l'adresse de cette base dans `DATABASE_URL` sur Render.

La commande refuse une base qui contient déjà des lignes ou qui n'est pas à la même migration : elle
n'écrase rien. Pour une copie à la main, avant une mise à jour par exemple :
`python -m flask --app app.main:create_app backup copie.bak`.
