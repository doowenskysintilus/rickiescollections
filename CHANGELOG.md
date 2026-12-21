# Changelog

## 0.42.0

- **Fournisseurs de cheveux** (perruques, lace, mèches) : JAZZWIGS, Dropship Beauty, Private Label
  Extensions, Helene Hair et Newtimes Hair, désactivés et « Non vérifié », avec ce que leur site
  publie et leurs options à votre marque. Commande `flask seed-hair`. Comparaison et questions à poser :
  `docs/suppliers/CHEVEUX.md`.
- *Fournisseurs* : pays livrés de chaque fournisseur, et filtres « Livre au Canada » et « Livre aux
  États-Unis ». Vide veut dire « non précisé », pas « aucun ».
- Lien du site ajouté pour Beauty Dropshipping et Jubilee (sa page de l'App Store Shopify : il n'a
  pas de site à lui). Relancez `seed-makeup` pour remplir les fiches existantes.

## 0.41.1

- *Fournisseurs* : chaque fournisseur montre les articles qu'il vend (cheveux, bijoux, maquillage,
  parfums, mode) et ce qu'il peut faire à votre marque (emballage avec logo, boîte cadeau, gravure,
  étiquettes…), annoncé sur son site ou confirmé par écrit. Filtres par articles et
  « Personnalisables à ma marque ».
- Lien du site officiel ajouté pour Branvas, Merryshine, MYNSU et Cosmetic Wholesale. Beauty
  Dropshipping et Jubilee n'ont pas d'adresse officielle connue : à saisir dans leur fiche.
- Les commandes `seed-jewelry`, `seed-makeup`, `seed-fragrance` et `seed-fashion` complètent les
  fiches des fournisseurs sans remplacer ce que vous avez saisi. Relancez-les après la mise à jour.
- *Statistiques › Vendeurs* : cadeaux de chaque vendeur et coût total (commission et cadeaux).

## 0.41.0

- **Commander sans compte** : un courriel suffit. Le lien « Recevoir le lien », après l'achat ou dans
  *Mon compte*, permet ensuite de choisir un mot de passe et de garder l'accès à la commande. Une
  adresse qui a déjà servi demande de se connecter. La connexion depuis la commande y revient, avec
  le panier.
- **Confirmation de commande** par courriel, en français ou en anglais : articles, total, adresse.
- **Versements aux vendeurs** (*Administration › Partenaires › Versements*) : commissions et cadeaux
  en argent, déjà versé, reste à verser. L'administrateur note chaque virement ; le vendeur voit son
  solde et ses versements dans son espace. Le site n'envoie pas d'argent.
- Un cadeau pris en argent s'ajoute tout de suite aux gains du vendeur. Il n'y a plus rien à marquer
  comme remis, et il ne peut plus être annulé une fois versé.
- *Statistiques* : le coût des cadeaux aux vendeurs est affiché et retiré du bénéfice.
- **Courriel du matin aux administrateurs**, seulement s'il y a quelque chose à traiter : commandes à
  vérifier, envois en échec, retours, remboursements, vendeurs à surveiller, cadeaux à offrir.
- **Sauvegarde chiffrée de la base** chaque nuit dans un espace R2 privé (`R2_BACKUP_BUCKET`), gardée
  30 jours. Commandes `flask backup` et `flask restore`.
- Migration 0026. L'API et le site doivent être publiés ensemble, et le minuteur Cloudflare redéployé.

## 0.40.1

- *Vendeurs* : « Ce que ses ventes vous laissent » retire aussi les cadeaux offerts dans les 12 derniers
  mois. Un article compte pour ce qu'il coûte chez le fournisseur, livraison comprise ; tant que le
  vendeur n'a pas choisi, le montant en argent est retiré.

## 0.40.0

- Classes de vendeurs (*Administration › Partenaires › Classes*) : Bronze, Argent, Or, Platine,
  Diamant et Élite. Chaque classe a ses deux minimums par trimestre (commandes et ventes), sa
  commission et son cadeau. Elles remplacent la commission unique et les cadeaux aux 3 premiers.
- Un vendeur monte dès que les deux minimums sont atteints (vérifié chaque nuit ; une classe par
  trimestre à partir de Platine). Il descend d'une seule classe, 15 jours après la fin du trimestre.
  Au-delà de 20 % de commandes remboursées, il ne monte pas et un avertissement s'affiche dans
  *Vendeurs*. L'administrateur peut aussi fixer la classe à la main.
- Commission calculée article par article, figée à la commande, limitée au tiers de ce que
  l'article laisse après le fournisseur, la livraison et les frais, et réduite en cas de remboursement.
- Cadeau du trimestre : minimum de la classe, plus une part des ventes et un montant par article
  au-dessus des minimums, sans dépasser le maximum. Après l'accord de l'administrateur, le vendeur a
  30 jours pour choisir l'argent ou des articles de la boutique ; sans choix, il reçoit l'argent.
- Espace vendeur en français et en anglais : classe, progression, calcul du cadeau et choix.
  Courriel d'avertissement 30 jours avant la fin du trimestre si la classe est menacée.
- Un changement des classes s'applique au trimestre suivant.
- Migration 0025. L'API et le site doivent être publiés ensemble, et le minuteur Cloudflare redéployé.

## 0.39.0

- Récompenses des vendeurs (*Administration › Partenaires › Récompenses*) : classement de chaque
  trimestre par nombre de ventes ou par chiffre d'affaires, sans les commandes annulées ni les
  montants remboursés. Les 3 premiers, à partir de 5 ventes, peuvent recevoir un article de la
  boutique, 15 jours après la fin du trimestre et avec l'accord de l'administrateur. Un cadeau au
  plus par vendeur et par trimestre.
- Suivi *À remettre* / *Remis*, courriel au gagnant, cadeaux visibles dans son espace vendeur.
- Migration 0024. L'API et le site doivent être publiés ensemble.

## 0.38.4

- Boutique : changer de catégorie retire tous les choix qui ne la concernent pas (taille, matière et
  public de la mode, famille et notes des parfums, texture et longueur des cheveux), dans la page
  comme dans son adresse.
- La catégorie *Parfums* montre les filtres des parfums.
- Site en anglais : `/en` s'affiche en anglais aussi avec `next dev -H 127.0.0.1`.

## 0.38.3

- Boutique : la texture et la longueur choisies sont retirées quand on passe à une catégorie sans
  cheveux (bijoux, maquillage, parfums, mode).

## 0.38.2

- Boutique : les filtres *Texture* et *Longueur* ne s'affichent plus pour les bijoux, le maquillage et
  les parfums, sous-catégories comprises.

## 0.38.1

- Recherche et filtres : couleur, taille, notes de parfum et catégories se trouvent en français comme
  en anglais (*brown* trouve *brun*), avec ou sans accent, au masculin comme au féminin
  (*noire* trouve *noir*). Les traductions saisies par l'équipe sont prises en compte.

## 0.38.0

- Un article n'est mis en vente que si **tous** ses textes existent en français et en anglais : nom,
  description, modèles, couleurs et autres options, notes de parfum, entretien, fermeture, photos,
  catégorie, conseil du guide des tailles et conditions de retour.
- Fiche produit : section *Textes en anglais*, les deux langues côte à côte. Les mots courants sont
  déjà traduits et restent modifiables.
- Ajouter un texte en français seul retire l'article de la boutique jusqu'à sa traduction.
- Ensembles et collections : nom et description exigés dans les deux langues.
- Migration 0023. Les articles déjà en vente sans anglais sont retirés au contrôle automatique, chaque heure.

## 0.37.0

- Site en anglais : chaque page de la boutique existe sous `/en`, avec un lien *English / Français*
  dans l'en-tête et le menu. Pages légales comprises, à faire relire par un juriste. Les titres et
  descriptions anglais se saisissent dans l'administration (produits, ensembles, collections) ;
  sans eux, la boutique montre le français. L'administration reste en français.
- Référencement : `/sitemap.xml`, `/robots.txt`, adresse canonique et version de l'autre langue,
  données produit (prix, stock, avis), fil d'Ariane et image de partage.
- Adresses enregistrées : proposées au moment de commander, gérées dans *Mon compte*.
- Suppression du compte par le client, avec son mot de passe. Les commandes sont conservées.
- Mesure des visites sans témoin, dans *Administration › Statistiques*.
- En-tête : ne déborde plus sur tablette ni sur un très petit téléphone.
- Migration 0022. L'API et le site doivent être publiés ensemble.

## 0.36.4

- Recherche par photo : un objet que la boutique ne vend pas (un téléphone, par exemple) ne propose
  plus une perruque. Ressemblance minimale relevée de 0,30 à 0,50, mesurée sur de vraies photos.

## 0.36.3

- Boutique : sur un écran peu haut, le filtre défile seul et reste accessible en entier ; le bouton
  *Capturer* du scanner reste toujours visible.

## 0.36.2

- Recherche par photo ou code-barres sans changer de page : caméra et import d'image dans le champ
  de recherche de la boutique et du menu, résultats au même endroit. `/recherche-photo` renvoie
  vers la boutique.

## 0.36.1

- Boutique : les articles se mettent à jour dès qu'on tape ou qu'on choisit un filtre, sans bouton.
  Même chose pour la recherche des listes Produits, Promos et Fournisseurs de l'administration.

## 0.36.0

- Page *Paramètres* dans l'administration : frais de paiement, marge minimale, forfaits de
  livraison, taxes Stripe, source des taux de change, moyens de paiement (carte, Klarna, Afterpay,
  Affirm) et commission des vendeurs. Effet sans redémarrage, chaque changement au journal.
- Menu de l'administration regroupé ; *Articles* ouvre la liste par catégorie.
- « Créer ma boutique » remplace « Créer mon lien ».
- Migration 0021, puis `flask seed-rbac` (permission `settings.manage`).

## 0.35.0

- Sécurité des comptes, avant la mise en production :
  - Mot de passe oublié : lien par courriel, valable une heure, utilisable une fois.
  - Confirmation de l'adresse : lien envoyé à l'inscription, valable deux jours, renvoi depuis
    *Mon compte*. Une adresse non confirmée peut toujours commander.
  - Connexion en deux étapes avec une application d'authentification (code QR ou clé), dans
    *Mon compte*. Obligatoire pour l'équipe en production (`ADMIN_MFA_REQUIRED`).
  - Compte bloqué 15 minutes après 10 mots de passe ou codes faux de suite.
  - Nouvelles commandes `flask reset-mfa`, `rotate-credentials` et `purge-tokens` ; tâche
    quotidienne `purge-tokens`.
  - Migration 0020. L'API et le site doivent être publiés ensemble.

## 0.34.2

- Photos fournisseurs et pages produit : la connexion se fait vers l'adresse déjà vérifiée comme
  publique (le certificat reste vérifié pour le nom du site). Une seconde réponse DNS ne peut plus
  diriger le téléchargement vers une adresse interne. Les redirections des pages produit (3 au plus)
  sont vérifiées une à une.

## 0.34.1

- Mode, phase 9 : documentation et revue de sécurité ciblée du module Mode.
  - Nouveau test de sécurité : un client connecté reçoit 403 sur chacune des routes
    d'administration, sans exception.
  - Revue sans faille confirmée : webhooks Syncee et Stripe (signature HMAC en temps constant,
    clé obligatoire, événement traité une fois, état relu chez Syncee), identifiants fournisseurs
    chiffrés, routes Mode protégées par permission, commandes visibles par leur seul client, liens
    affichés en boutique limités à http et https, photos fournisseurs lues en https vers des
    adresses publiques seulement. Un point reste à durcir avant d'accepter des catalogues de
    sources non fiables : l'adresse vérifiée n'est pas réutilisée pour la connexion (voir
    SECURITY.md).
  - SECURITY.md, DATABASE.md (migrations 0016 à 0019) et DEPLOYMENT.md mis à jour.

## 0.34.0

- Mode, phase 8 : retours et rentabilité.
  - Conditions de retour par catégorie (délai, échange, vente finale, texte au client), héritées de
    la catégorie au-dessus, affichées sur la fiche produit. Elles refusent seulement les demandes de
    taille, de couleur ou de changement d'avis : un défaut reste toujours pris en charge.
  - Échange : le client choisit une autre taille ou couleur du même article ; l'équipe accepte avec
    « échange » et le commande à la main.
  - Colis retour : transporteur, suivi, étiquette quand le fournisseur en donne une, date de
    réception ; le client les voit sur sa commande.
  - Calculateur de prix : douane, frais d'importation et publicité par vente.
  - Migration 0019 : `category_return_policies`, colonnes du colis retour et de l'échange sur
    `return_requests`, valeur `EXCHANGE` de la résolution.

## 0.33.2

- Administration allégée, écran par écran :
  - Produits : une ligne compacte par produit, une recherche (titre ou marque), un filtre par statut
    et des pages de 20.
  - Fournisseurs : un tableau avec recherche, filtre Activés / Désactivés et pages de 20 ; un
    fournisseur désactivé n'affiche plus qu'un badge.
  - Fiche fournisseur : les 15 capacités d'emballage sont repliées sous un seul lien qui indique
    combien sont vérifiées ; la qualité des articles tient dans une liste de 10 par page.
  - Promos : le formulaire de groupe est replié ; chaque article tient sur deux lignes, son
    formulaire s'ouvre avec « Mettre en promo » ou « Modifier la promo » ; recherche et pages de
    20.
  - Prix : les prix conseillés vont par pages de 10, les articles sous la marge minimale en
    premier.
  - Statistiques : le tableau détaillé va par pages de 20.
  - Parfums : même présentation que Mode (compteurs non nuls seulement, tableaux de 5 lignes puis
    « Voir les N », un seul message sans vente).
  - Collections : une ligne compacte par collection.
- La recherche, les filtres et la page restent dans l'adresse : l'écran reste rendu par le serveur
  et peut être partagé.

## 0.33.1

- Tableaux de bord Statistiques, Parfums et Mode : les commandes de la période, les remboursements,
  les nouveaux clients, les stocks, les commandes par statut et les retours sont filtrés et comptés
  par la base de données au lieu d'être tous lus en mémoire. Les variantes, offres et fournisseurs
  des lignes sont chargés en une fois : le nombre de requêtes ne grandit plus avec le nombre de
  commandes (test à l'appui).
- Tableau de bord Mode : chaque tableau renvoie ses 50 meilleures lignes au plus (les totaux restent
  calculés sur tout) et la liste des variantes indisponibles 100 au plus, avec le total exact.
- Écran allégé : « À traiter » ne montre que les compteurs non nuls, le reste tient sur une ligne ;
  les tableaux montrent 5 lignes puis « Voir les N » ; une période sans vente affiche un seul
  message au lieu de six tableaux vides.

## 0.33.0

- Mode, phase 7 : tableau de bord *Admin > Mode* (`GET /api/v1/admin/stats/fashion`,
  permission `orders.manage`). Chiffres actuels : articles en vente, en rupture, tailles ou
  couleurs indisponibles (aucun fournisseur ne les a en stock, liste par variante), fournisseurs
  actifs, commandes à expédier, en cours chez les fournisseurs, expédiées, bloquées, retours à
  traiter. Sur la période : chiffre d'affaires des articles, coût fournisseurs et port, marge brute,
  articles les plus vendus, marques, ventes par catégorie et par pays, fournisseurs, motifs de
  retour.
- Les libellés des motifs de retour sont partagés entre *Commandes* et le tableau de bord Mode.
- Aucune migration.

## 0.32.0

- Mode, phase 6 : page *Mode* (rayons, looks, nouveautés, meilleures ventes) et pages de rayon
  `/mode/femme`, `homme`, `unisexe`, `enfant`, `chaussures`, `sacs`, `accessoires`, avec leurs
  sous-catégories. Lien *Mode* dans l'en-tête et le pied de page.
- Recherche : filtres `gender` (le genre indiqué sur la fiche Mode, sinon celui de la catégorie où
  l'article est rangé), `size` (taille ou pointure de la variante, sans tenir compte de la casse)
  et `material` (matière de la composition indiquée ; le cuir synthétique ne sort jamais pour le
  cuir véritable). La boutique montre ces filtres dès qu'on regarde de la mode.
- Comparaison des articles de mode (`/mode/comparer`, bouton *Comparer* sur leur fiche), séparée de
  celle des parfums : tailles et prix, matières, coupe, origine, entretien, et pour les sacs
  fermeture, compartiments et bandoulière. Un fait non indiqué s'affiche « Non communiqué ».
- Démo : `--keep` relance `seed-fashion`, pour qu'une base gardée reçoive les nouvelles catégories
  et collections.
- Aucune migration.

## 0.31.0

- Mode, phase 5 : collections et looks (*Admin > Collections*, pages *Collections* de la
  boutique). Une collection réunit des articles par style ou par saison ; un look réunit jusqu'à
  12 pièces (vêtement, chaussures, sac, bijoux, accessoires), chacune avec son rôle. Seuls les
  articles publiés sont montrés ; une collection sans article publié ne peut pas être publiée.
- Page d'un look : le client garde les pièces voulues, choisit la taille et la couleur de chacune,
  puis ajoute le look entier ou sa sélection au panier, en lignes séparées et au prix de chaque
  fiche (`POST /api/v1/cart/items/batch` : tout ou rien). La page dit que les pièces peuvent arriver
  en plusieurs colis ; la commande multi-fournisseurs existante s'applique. Un look à prix réduit
  reste un ensemble virtuel.
- `flask seed-fashion` crée les 15 collections du département (Casual, Chic, Élégant, Business,
  Streetwear, Sport, Luxe, Minimaliste, Soirée, Vacances, Mariage, Été, Hiver, Printemps, Automne),
  vides et en brouillon.
- Mise à jour : `alembic upgrade head` (migration 0018), puis `flask seed-fashion`.

## 0.30.0

- Mode, phase 4 : un article de fournisseur s'importe comme vêtement, chaussure, sac ou accessoire
  de mode. Les options nommées par le fournisseur (Size, Taille, Pointure, Color, Couleur, Width,
  Largeur) remplissent la taille, la couleur et la largeur de chaque variante ; une autre option
  reste dans le nom de la variante. Le poids donné (g, kg, lb, oz) et le code-barres (champ
  `barcode` de Syncee) sont repris. La composition, l'origine et l'entretien ne sont jamais déduits :
  ils se saisissent dans la fiche mode, avec leur source.
## 0.29.0

- Webhooks Syncee : `POST /api/v1/webhooks/syncee`, signature HMAC vérifiée avec
  `SYNCEE_HMAC_KEY`, chaque événement traité une fois. Une commande payée ou expédiée et un produit
  créé, modifié ou retiré sont relus chez Syncee puis mis à jour ; Syncee indisponible : réponse 503
  et renvoi par Syncee.
- Ajout de produits au catalogue Syncee depuis la page du fournisseur (250 identifiants au plus), avec
  la réponse de Syncee par liste (ajoutés, accès non accordé, code d'activation requis, limite de
  l'abonnement…).

## 0.28.0

- Mode, phase 3 : fournisseurs étudiés dans leur documentation officielle (relevé du 2026-12-19,
  `docs/suppliers/MODE.md`). `flask seed-fashion` crée les fiches de Syncee, BrandsGateway, BigBuy,
  Trendsi, FashionGo, Spocket et Avasam, désactivées et « Non vérifié ».
- Connecteur Syncee (Connector API v1) : catalogues lus page par page, une ligne par variante (prix,
  devise, stock) ; commande envoyée après le paiement du client avec une clé d'idempotence, renvoyée
  une fois avec la même clé si la réponse se perd ; statut et suivi. Rien n'est débité : les
  commandes se paient sur syncee.com. Jeton dans *Admin > Fournisseurs* ou `SYNCEE_API_TOKEN`.
- Pas de connecteur pour BrandsGateway ni BigBuy malgré leur API : la devise et le sens des prix
  (BrandsGateway) ou la livraison au Canada et aux États-Unis (BigBuy) ne sont pas documentés.

## 0.27.0

- Mode, phase 2 : guides des tailles (*Admin > Guides des tailles*), un par marque et par
  catégorie, recopié du guide que la marque publie : source obligatoire, colonnes EU, US, UK,
  poitrine, tour de taille, hanches, entrejambe et longueur du pied, seulement celles que la marque
  donne. Aucune conversion universelle : un article n'affiche que le guide de sa propre marque, pour
  sa catégorie ou la famille au-dessus.
- Page article : tableau *Guide des tailles* repliable, avec sa source.
- Largeur des chaussures : nouvelle option de modèle (fiche du modèle et générateur de
  combinaisons), demandée au client comme la taille.
- Mise à jour : `alembic upgrade head` (migration 0017).

## 0.26.0

- Mode, phase 1 : quatre types d'article (vêtement, chaussures, sac, accessoire de mode) et la
  catégorie « Mode » (`flask seed-fashion`, 3 niveaux : femme, homme, unisexe, enfant, chaussures
  femme et homme, sacs, accessoires).
- Fiche *Mode* d'un article (admin) : public visé, composition par partie (extérieur, doublure,
  semelle…), pays d'origine, entretien, coupe, système de tailles, saisons ; pour un sac, fermeture,
  compartiments et longueur de bandoulière. Une matière ou une origine exige sa source (fiche du
  fournisseur, étiquette) ; les parts d'une même partie ne dépassent jamais 100 %. Le cuir
  synthétique est une matière distincte du cuir véritable. Une information inconnue reste vide.
- Page article : section *Matières et entretien* quand la fiche existe.
- Retours : nouveaux motifs *Taille qui ne convient pas*, *Couleur qui ne convient pas* et *Non
  conforme à la description* (mêmes délais qu'un changement d'avis, ou qu'une erreur d'article
  pour le dernier).
- Mise à jour : `alembic upgrade head` (migration 0016), puis `flask seed-fashion`.

## 0.25.0

- Recherche par SKU et par code-barres : la barre de recherche trouve un article par son SKU ou
  son EAN/UPC, et la recherche par photo lit d'abord le code-barres de l'image (EAN, UPC, Code 128,
  QR…, lecteur zxing-cpp sur le serveur) avant de comparer les ressemblances. Une étiquette UPC-A
  retrouve le même code enregistré en EAN-13. La photo envoyée passe de 640 à 1600 px.
- *Scanner avec la caméra* : la caméra s'ouvre comme viseur, rien n'est pris ni envoyé avant que
  le client appuie sur *Capturer* ; l'image capturée est analysée comme une image choisie (code-barres
  d'abord, puis ressemblance). Un code-barres qui désigne un seul article ouvre sa fiche.
- Limite de requêtes par visiteur sur toute l'API (`RATE_LIMIT_DEFAULTS`, 300 par minute et par
  route par défaut), plus une limite par adresse sur la connexion et l'inscription. Le site
  transmet l'adresse du visiteur avec une clé partagée (`STOREFRONT_KEY`, la même des deux côtés,
  obligatoire en production) ; sans la clé, l'adresse transmise est ignorée.
- Un remboursement refusé par Stripe peut être refait (*Rembourser à nouveau*), sous une nouvelle
  clé ; un remboursement réussi ne l'est jamais deux fois.
- CJdropshipping : la synchronisation lit le prix et le stock de l'entrepôt d'expédition des SKU
  déjà importés.

## 0.24.0

- Remboursement automatique : un retour accepté avec remboursement est envoyé à Stripe (montant
  payé pour l'article, une seule fois par demande grâce à une clé d'idempotence). Le bouton
  *Vérifier* de *Admin > Commandes* reprend un envoi interrompu sans rembourser deux fois
  (`POST /admin/returns/<id>/refund`).
- Taxes de vente par Stripe Tax, si `STRIPE_AUTOMATIC_TAX=true` : calculées sur l'adresse de
  livraison, ajoutées au prix, gardées à part du chiffre d'affaires (`orders.tax_total`).
- Connecteur CJdropshipping : test de connexion, création de commande non payée (rien n'est
  prélevé), recherche, état et suivi du colis. Variables `CJ_*`. Catalogue par fichier de prix.
- Courriels de colis en français et en anglais dans le même message.
- Générateur de combinaisons : teintes et finis (maquillage).
- Page *Livraison* : mention des courriels de suivi.

## 0.23.0

- Sélecteur d'options : une combinaison épuisée est barrée, une combinaison qui n'existe pas
  avec les autres choix est en pointillés.
- Photo par couleur : chaque photo peut montrer une couleur (migration 0015,
  `product_images.color`) ; la galerie montre celles de la couleur choisie, plus celles de
  toutes les couleurs. La couleur choisie est dans l'adresse (`?couleur=`).
- Générateur de combinaisons dans l'admin : longueurs × couleurs × tailles, décochables, créées
  ensemble ou pas du tout (`POST /admin/products/<id>/variants/batch`). Couleur, longueur et
  taille d'un modèle se corrigent dans sa fiche.

## 0.22.0

- Courriel au client quand un colis part et quand il est livré, une seule fois par colis. Envoi
  par SMTP (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `MAIL_FROM`) avec la
  synchronisation du suivi ; sans configuration, les messages attendent dans la table
  `notifications`, et ceux de plus de 7 jours ne partent plus.
- Historique de chaque colis dans *Mon compte > Commandes*.

## 0.21.0

- Parfums, huitième étape (qualité). Les dix scénarios de commande de la spécification sont des tests
  de bout en bout (`backend/tests/test_fragrance_scenarios.py`), dont le fournisseur qui ne répond pas
  (jamais relancé automatiquement) et la rupture après paiement (commande à traiter, paiement gardé).
- Documentation : parcours de mise en vente d'un parfum, correspondance des tables, tests et limites
  connues dans `docs/suppliers/PARFUMS.md`.

## 0.20.0

- Parfums, septième étape (interface). Page *Parfums* : choix par public, famille olfactive et marque,
  recherche « Trouver mon parfum » (famille, intensité, occasion, saison, note, budget), parfums classés
  par ventes.
- Boutique : filtres parfum (public, famille, concentration, intensité, occasion, saison, note,
  contenance) quand `type=FRAGRANCE`, et tri « Les plus vendus » pour tous les produits. Un parfum dont
  la fiche ne dit rien sur un critère n'apparaît pas pour ce critère.
- Fiche produit : favoris, comparaison (jusqu'à quatre parfums, page *Comparer*), avis clients et
  produits proches (notes, famille et public communs pour un parfum ; catégorie et marque sinon).
- Avis vérifiés : seul un client dont la commande du produit a été livrée peut noter (1 à 5) et
  commenter ; un avis par client et par produit, modifiable. Affichage du prénom et de l'initiale. Page
  *Admin > Avis* pour masquer ou réafficher un avis.
- Page *Mon compte > Mes favoris*.
- *Admin > Parfums* : parfums en vente, en rupture, fournisseurs actifs, commandes à expédier,
  expédiées, bloquées, commandes fournisseurs en cours ; marge par parfum et par marque, ventes par
  pays, et par fournisseur avec ses commandes livrées et en échec. Les statistiques générales ont un
  onglet *Pays*.
- API : filtres `audience, family, concentration, intensity, occasion, season, note, volume` et
  `sort=popular` sur `GET /products` ; `GET /products/<slug>/similar`, `GET /products/<slug>/reviews`,
  `PUT /products/<slug>/reviews/mine`, `GET|PUT|DELETE /account/favorites[/<id>]`,
  `GET /admin/reviews`, `PUT /admin/reviews/<id>/visibility`, `GET /admin/stats/fragrance`.
  Migration 0014.

## 0.19.0

- Parfums, sixième étape (coffrets). Les coffrets de parfums utilisent les lots existants (*Admin >
  Ensembles*) : coffret assemblé par un fournisseur, ou lot virtuel livré en plusieurs colis avec un
  suivi par colis et l'avertissement au client.
- Chaque parfum d'un coffret suit son approbation de transport : pays et provinces approuvés pour son
  fournisseur (ou l'assembleur), paiement refusé ailleurs.
- Un coffret physique qui contient un parfum exige en plus de l'assembleur une quantité minimale saisie
  (1 pour la vente à l'unité ; au-delà, le coffret reste bloqué) et un délai de préparation. Les
  coffrets sans parfum ne changent pas.

## 0.18.0

- Parfums, cinquième étape (transport). Sur la fiche d'un parfum, section *Transport* : une décision par
  article fournisseur (à vérifier, approuvé, approuvé avec restrictions, destination non desservie), avec
  la classe de transport, l'alcool, la fiche de sécurité, l'avion, les transporteurs, les pays (Canada,
  États-Unis), les provinces ou États exclus, l'emballage, les documents, la douane et la preuve écrite.
  Une approbation sans ces informations est refusée.
- Un parfum ne se publie qu'avec au moins un article approuvé pour un pays où le fournisseur livre.
  Retirer l'approbation retire le parfum de la vente.
- Le paiement est refusé avant toute réservation quand un article ne peut pas être livré au pays ou à la
  province de l'adresse. Les autres produits ne changent pas.
- Un colis confié à un transporteur absent de la liste approuvée met la commande « à traiter » et
  affiche un avertissement dans *Admin > Commandes* (jamais au client).
- API : `GET /admin/products/<id>/shipping`, `PUT /admin/supplier-products/<id>/shipping`. Migration 0013.

## 0.17.0

- Parfums, quatrième étape (prix et marges), valable pour tous les produits. Nouvelle page *Admin > Prix*.
- Calculateur : prix fournisseur, port, personnalisation, emballage, frais de paiement, taxes, frais
  d'exploitation, commission vendeur et marge visée. Il donne le coût total, le prix minimum rentable, le
  prix conseillé, la marge brute, la marge après frais variables et le bénéfice estimé. La marge brute
  n'est plus présentée comme un bénéfice.
- Marge visée par catégorie (héritée de la catégorie au-dessus, 30 % par défaut). Elle sert aux prix
  conseillés et au prix proposé à l'import. Prix conseillés appliqués seulement sur demande, en lot ;
  une promo en cours garde son pourcentage.
- Prix fixe facultatif dans l'autre devise (USD ou CAD) par modèle. Sans lui, le prix est converti. Le
  panier, la commande, les ensembles, la recherche, le tri, les alertes et la limite des promos le
  prennent en compte.
- Taux de change saisis dans la page Prix (USD et EUR en CAD, les quatre paires sont enregistrées), ou
  relus chaque jour à la Banque du Canada si `EXCHANGE_RATE_SOURCE=bank_of_canada`. Un écart de plus de
  20 % doit être confirmé. Chaque commande garde les taux du jour et le port du fournisseur.
- Statistiques : la marge brute retire maintenant le port des fournisseurs, au taux de la commande ;
  nouvelles tuiles « Marge après frais » et « Frais de paiement estimés ».
- API : `GET /admin/exchange-rates`, `PUT /admin/exchange-rates/cad`, `POST /admin/exchange-rates/refresh`,
  `GET /admin/pricing/categories`, `PUT /admin/categories/<id>/margin`, `GET /admin/pricing/suggestions`,
  `POST /admin/pricing/apply`. Nouvelle tâche planifiée `refresh-rates`. Migration 0012.

## 0.16.0

- Parfums, troisième étape (connecteurs). Import d'un fichier CSV ou JSON de prix et de stock pour tout
  fournisseur, sur sa fiche. Séparateur, encodage et noms de colonnes français ou anglais sont reconnus.
  Une valeur ambiguë (« 1,234 ») est refusée avec son numéro de ligne, et une seule ligne refusée
  annule tout le fichier. API : `POST /admin/suppliers/<id>/file`.
- Un fichier de stock garde les noms et les coûts ; un fichier de prix garde le stock. Les articles absents
  ne passent en rupture que si le fichier est déclaré complet.
- Connecteur DropFragrance, en lecture seule : catalogue, prix et stock des marques reliées au
  fournisseur. Écrit d'après la documentation officielle et testé avec des réponses simulées ; jamais
  essayé avec un vrai compte. Les commandes se passent à la main (`docs/suppliers/DROPFRAGRANCE.md`).
- Le code-barres fourni par le fournisseur est repris sur le produit créé, s'il est valide.
- Nouvelles variables, facultatives : `DROPFRAGRANCE_API_KEY`, `DROPFRAGRANCE_API_BASE_URL`. Aucune
  migration.

## 0.15.0

- Parfums, deuxième étape (marques et fournisseurs). Fiche de chaque fournisseur, de tout type de
  produit : site, pays livrés, entrepôts, délais, frais, marques, politique de dropshipping,
  documentation de l'API. La page liste ce qu'il reste à demander.
- Statut de vérification : non vérifié, en cours, vérifié, API documentée, gestion à la main, inactif,
  refusé. Une approbation demande une preuve. « Inactif » et « Refusé » désactivent le fournisseur et
  retirent de la vente les produits qui ne dépendent que de lui. API :
  `PUT /admin/suppliers/<id>/profile` et `PUT /admin/suppliers/<id>/review`.
- Un parfum ne peut être mis en vente que par un fournisseur vérifié.
- Nouvelle page Marques dans l'administration : ajout d'une marque avec son fournisseur, justificatif par
  fournisseur et par pays, changement de type. API : `GET /admin/brands`, `PATCH /admin/brands/<id>`.
- Correction : une marque créée depuis la page « Nouveau produit » était toujours enregistrée comme la
  nôtre, ce qui évitait la vérification du droit de revente. **Vérifiez le type des marques déjà
  créées** sur la page Marques.
- Ajout d'un fournisseur et conditions de retour depuis l'administration. Quatre services d'emballage de
  plus : flacon, bouchon, étiquette et stockage des emballages.
- `flask seed-fragrance` crée aussi six fiches de fournisseurs, désactivés et non vérifiés
  (`docs/suppliers/PARFUMS.md`).
- Mise à jour : `alembic upgrade head` (migration 0011), puis `flask seed-fragrance`.

## 0.14.0

- Parfums, première étape (catalogue). Nouveau type de produit « Parfums », avec une famille et
  ses catégories : femmes, hommes, unisexes, brumes, coffrets, marque propre (`flask seed-fragrance`,
  catégories seulement : aucune marque, aucun parfum ni fournisseur n'est créé).
- Fiche du parfum, sur la page du produit dans l'administration : concentration, famille olfactive,
  public, intensité, notes de tête, de cœur et de fond, occasions, saisons. Tout est facultatif ; un
  champ vide n'apparaît pas dans la boutique. API : `PUT /admin/products/<id>/fragrance`.
- Chaque modèle, de tout type de produit, accepte un volume, un code-barres (chiffre de contrôle
  vérifié), un poids et des dimensions de colis. Seul le volume est montré aux clients.
- Les parfums suivent les mêmes règles de conformité cosmétique et de retour que le maquillage.
- Aucun parfum ne peut être mis en vente pour l'instant : l'approbation du transport (étape 5)
  n'existe pas encore.
- Mise à jour : `alembic upgrade head` (migration 0010).

## 0.13.0

- Nouveau produit : coller l'adresse de la page du produit chez le fournisseur remplit le nom, la
  description, les photos (à cocher), le prix, la devise, la marque et la référence, lus dans les
  données schema.org ou Open Graph de la page. Tout reste modifiable avant et après la création.
  Les sites qui refusent la lecture automatique se remplissent à la main. API :
  `POST /admin/products/from-link` (30 lectures par minute).
- Import depuis l'API d'un fournisseur : l'adresse web et le prix deviennent facultatifs. Vides,
  l'adresse vient du nom et le prix est le plus bas qui garde 30 % de marge ; la description du
  fournisseur est reprise.
- Promos : le rabais se saisit en pourcentage ; le prix promo est calculé et arrondi au cent. Un
  groupe entier se met en promo ou se retire d'un coup : toute la boutique, une famille (avec ses
  catégories), une catégorie, une marque ou un type de produit. API : `PUT /admin/sales/group` et
  `POST /admin/sales/group/clear` ; `PUT /admin/variants/<id>/sale` prend `percent` au lieu de
  `sale_price`.
- Promos sans perte : pendant la saisie du rabais, la page montre pour chaque article le prix
  payé par le client, le coût fournisseur (le plus cher), les frais de paiement, la commission
  vendeur et la marge, avec sa baisse. Le champ refuse tout rabais qui laisse moins que
  la marge minimale, et l'API aussi (`sale_below_margin`, 422) ; pour un groupe, un seul article
  sous ce seuil bloque tout.
  `GET /admin/articles` renvoie en plus `cost`, `max_percent`, `fee_rate`, `fee_fixed`,
  `commission_percent` et `min_margin_percent`. Un article sans coût fournisseur connu n'a pas de limite.
- Marge minimale : la boutique garde au moins 10 % du prix payé par le client, après le
  fournisseur, les frais de paiement et la commission vendeur (`MIN_MARGIN_RATE`). Les alertes de
  prix et la marge des ensembles suivent la même règle ; elles ignoraient la commission.
- Un nouveau prix courant garde le même pourcentage de rabais. Avant, un prix baissé sous le prix
  promo faisait échouer l'enregistrement.

## 0.12.0

- Tableau de bord : menu à gauche qui reste visible au défilement, titre sans bandeau photo.
- Page Statistiques (`/admin/statistiques`, droit `orders.manage`) : chiffre d'affaires, commandes,
  panier moyen, articles vendus, coût fournisseurs, commissions, remboursements, marge brute estimée
  et nouveaux clients, comparés à la période précédente ; courbe par jour ou par mois ; détail par
  produit, famille, catégorie, type, marque, fournisseur, vendeur et client. API : `GET /admin/stats`.
- Page « Mes ventes » pour chaque vendeur (`/vendeur/ventes`) : gains, ventes, montant vendu, articles,
  gain moyen et gains depuis le début ; courbe des gains ; ventes et gains par produit ; dix
  dernières ventes. Ni coût fournisseur, ni marge, ni nom de client. API : `GET /account/seller/stats`.

## 0.11.0

- Recherche dans le menu de toutes les pages, et champ toujours visible dans la boutique.
- Les mots sont cherchés dans le titre, la marque, la catégorie, la description, la texture et la
  couleur, dans n'importe quel ordre, sans tenir compte des accents ni des pluriels.
- Les ensembles apparaissent dans les résultats. Tri par pertinence, nouveautés ou prix.
- Recherche par photo (appareil photo ou image) avec le modèle DINOv2 small, sur le serveur : la photo
  n'est ni conservée ni envoyée à un tiers.
- Mise à jour : `alembic upgrade head` (migration 0009), puis `flask index-photos` jusqu'à « 0 ». La
  tâche `index-photos` s'en charge aussi chaque heure. Render passe à un seul processus (mémoire).

## 0.10.0

- Ensembles d'articles : lots virtuels, coffrets physiques, ensembles au choix et cadeaux, à prix fixe
  ou avec remise, emballage en option et message sur carte. Les box par abonnement restent désactivées.
- Un coffret physique exige la confirmation écrite de l'assembleur. S'il ne peut plus être assemblé, le
  paiement est refusé : il n'est jamais envoyé en plusieurs colis à la place.
- Un seul paiement, une commande par fournisseur. Les commandes avec emballage ou assemblage ne partent
  jamais par API : les consignes s'affichent dans « Commandes ».
- Chaque article d'un ensemble est remboursable à sa part exacte du prix.
- Profil d'emballage par fournisseur, avec source et date : voir `docs/suppliers/PACKAGING.md`.
- Mise à jour : `alembic upgrade head` (migration 0008), puis `flask seed-packaging`.

## 0.9.0

- Catégorie Maquillage (Teint, Yeux, Lèvres, Accessoires) et options de modèle : teinte, fini,
  format, formule, carnation. Filtre par teinte, ingrédients sur la fiche produit.
- Conformité cosmétique : fiche INCI, fabricant, lot, péremption ou durée après ouverture,
  documents, autorisation par marché (Canada, États-Unis, UE) sur preuves seulement. Un produit
  sans autorisation pour un pays livré ne peut pas être publié.
- Adaptateur Cosmetic Wholesale (API officielle, tests simulés seulement). Beauty Dropshipping
  attend sa documentation ; Jubilee en mode manuel.
- Retours cosmétiques : état de l'emballage, mauvaise teinte, réaction, périmé, emballage abîmé.
- Mise à jour : `alembic upgrade head` (migration 0007), puis `flask seed-makeup`.
  Enregistrez un taux EUR → CAD avant d'importer des articles Cosmetic Wholesale.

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
