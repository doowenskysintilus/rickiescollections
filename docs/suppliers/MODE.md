# Fournisseurs de mode

**État : aucun fournisseur de mode n'est vérifié ni connecté.** Ce tableau reprend ce que chaque
fournisseur publie lui-même. Rien n'a été confirmé par un contrat, un compte ou un appel d'API réel.
Informations relevées le 2026-12-19, marchés visés : Canada et États-Unis.

| Fournisseur | Ce qui est publié | Dans l'application | À demander |
| --- | --- | --- | --- |
| [Syncee](https://syncee.com/) | API documentée pour une boutique sur mesure ([référence](https://connect.syncee.com/v1/docs)) : catalogues, produits et variantes avec prix, devise et stock, commandes avec clé d'idempotence, suivi, webhooks signés (HMAC-SHA256). Commandes payées sur syncee.com | **Connecteur** : catalogue, commande, statut et suivi | Prix de la formule avec API ; livraison au Canada et aux États-Unis de chaque fournisseur ; confirmer que le prix de variante est bien le prix facturé |
| [BrandsGateway](https://brandsgateway.com/) | API documentée ([référence](https://nova.shopwoo.com/api/v1/docs)) : catalogue, commandes, paiement par portefeuille protégé par `request_key`, suivi, mode test. Formule « REST API/CSV » à 395 € par mois affichés | Fiche seulement | Devise des prix du catalogue ; si `regular_price` est le prix d'achat ou le prix conseillé ; pays livrés et délais |
| [BigBuy](https://www.bigbuy.eu/) | API documentée ([référence](https://api.bigbuy.eu/rest/doc)) : catalogue, prix de gros (`wholesalePrice`), stock, commandes, frais de port le plus bas par pays, suivi. Entrepôt en Europe | Fiche seulement | Livraison au Canada et aux États-Unis, offre mode, clé d'API (sur demande) |
| [Trendsi](https://www.trendsi.com/) | Dropshipping gratuit jusqu'à 500 produits listés ; livraison dans plus de 25 pays dont les États-Unis et le Canada, depuis les États-Unis et l'étranger | Fiche seulement | Une API (aucune publiée : Shopify et TikTok Shop seulement) |
| [FashionGo](https://www.fashiongo.net/) | Place de marché de gros, inscription avec permis de revendeur | Fiche seulement | Dropshipping et API (aucun trouvé) |
| [Spocket](https://www.spocket.co/) | Aucune documentation d'API officielle trouvée : `developers.spocket.co` n'existe pas | Fiche seulement | Une documentation officielle |
| [Avasam](https://www.avasam.com/) | API vendeur documentée ([aide](https://help.avasam.com/api)) : catalogue, stock, création de commande ; exemples au Royaume-Uni en livres | Fiche seulement | Livraison au Canada et aux États-Unis |

`flask seed-fashion` crée ces sept fiches, fournisseur désactivé et « Non vérifié ». Il ne modifie
jamais une fiche existante. Une fiche sans connecteur se gère à la main : prix par fichier, commandes
passées sur le site du fournisseur puis saisies dans *Admin > Commandes*.

Une API documentée ne suffit pas pour brancher un connecteur : la devise et le sens de chaque prix
doivent être écrits par le fournisseur. C'est pourquoi BrandsGateway reste sans connecteur tant que
son support n'a pas répondu par écrit.

## Connecter Syncee

1. Sur syncee.com, créez une boutique « Custom store (API) » et prenez une formule qui l'inclut.
2. Dans *Settings > Developer*, générez un jeton. Il ne s'affiche qu'une fois.
3. Dans *Admin > Fournisseurs > Syncee*, collez-le dans le champ *token* (il est chiffré et ne
   s'affiche plus), ou mettez-le dans `SYNCEE_API_TOKEN` sur le serveur. Jamais dans le code ni
   dans Git.
4. Cliquez *Tester la connexion* : l'application lit le compte (`GET /v1/account`). Le fournisseur
   n'est présenté comme connecté qu'après ce test réussi.
5. Sur syncee.com, mettez les produits voulus dans un catalogue. La synchronisation lit tous les
   catalogues, page par page ; si un produit est momentanément indisponible, rien n'est modifié et
   la lecture est refaite plus tard.
6. Vérifiez la fiche du fournisseur (preuve écrite) et l'autorisation de chaque marque avant de
   mettre en vente.

**Ce que fait le connecteur**

- Une ligne par variante. La référence fournisseur est `{syncee_id}/{variant_id}`, car une commande
  demande les deux identifiants ; le SKU et le code-barres de la variante sont gardés.
- Le coût est le `price` de la variante dans sa `currency` (CAD, USD ou EUR ; une autre devise est
  refusée).
- Une commande n'est envoyée qu'après le paiement du client. Elle part avec un `Idempotency-Key` égal à
  notre référence : si la réponse se perd, elle est renvoyée une fois avec la même clé, et Syncee
  rend la même commande au lieu d'en créer une seconde. Rien n'est débité : chaque partie se paie
  sur syncee.com.
- Syncee exige un code de province ou d'État pour le Canada et les États-Unis : une adresse dont la
  région n'est pas un code à deux lettres (QC, ON, NY…) est refusée avant l'envoi.
- Statut : une commande est payée quand toutes ses lignes le sont ; elle est entièrement expédiée
  quand chaque ligne a un numéro de suivi.
- Syncee ne permet pas de retrouver une commande par notre référence : une commande restée sans
  réponse se vérifie à la main sur syncee.com.

**Ajouter des produits depuis l'application** : sur la page *Admin > Fournisseurs > Syncee* (jeton
enregistré), collez les syncee_id choisis sur syncee.com, 250 au plus par envoi. Ils vont dans
votre premier catalogue Syncee, créé sous le nom « Rickie Collection » s'il n'y en a aucun. La
réponse de Syncee est affichée par liste : ajoutés, déjà présents, accès demandé, accès non accordé,
code d'activation requis, au-delà de la limite de l'abonnement, introuvables. Rien n'est mis en
vente : les produits arrivent avec la synchronisation ou le webhook, puis s'importent comme les
autres.

## Importer un article de mode

Sur la page du fournisseur, *Importer* avec le type Vêtements, Chaussures, Sacs et maroquinerie ou
Accessoires de mode crée un brouillon. Chaque variante reprend du fournisseur :

- la couleur, la taille et la largeur, quand ses options s'appellent Color/Couleur,
  Size/Taille/Pointure ou Width/Largeur (une autre option reste dans le nom de la variante) ;
- le poids, s'il est donné en g, kg, lb ou oz, et le code-barres.

La composition, le pays d'origine, l'entretien et le public ne sont jamais déduits d'un titre ou
d'une photo : remplissez la fiche mode du brouillon avec la source où ils sont écrits.

## Collections et looks

*Admin > Collections* : une collection réunit des articles par style ou par saison, un look jusqu'à
12 pièces portées ensemble, chacune avec son rôle (« Robe », « Sac »). Un look n'est pas un
coffret : chaque pièce garde son prix, son stock et son fournisseur, et le client l'achète seule,
avec d'autres, ou avec tout le look. Les pièces vont au panier en lignes séparées, puis la commande
est répartie entre les fournisseurs comme toute commande : la page du look ne promet jamais un colis
unique. Pour vendre un look à prix réduit, créez un ensemble virtuel dans *Admin > Ensembles*.

Un article non publié reste dans la liste de l'admin mais n'apparaît pas en boutique ; une
collection dont aucun article n'est publié ne peut pas être publiée et disparaît de la boutique si
son dernier article est retiré.

## Rayons et filtres de la boutique

Les rayons Femme, Homme, Unisexe et Enfant prennent le public indiqué sur la fiche Mode ; un
article dont la fiche ne l'indique pas compte pour le rayon de sa catégorie (un article rangé sous
*Vêtements femme* ou *Chaussures femme* va dans Femme). Renseignez « Pour » sur la fiche quand la
marque le dit : il passe avant la catégorie. Les filtres Taille et Pointure lisent l'option
`size` des variantes, telle que le fournisseur l'écrit ; le filtre Matière lit la composition de
la fiche. Un article sans composition indiquée n'apparaît sous aucune matière.

## Retours, échanges et conditions de retour

Dans **Administration › Conditions de retour**, fixez vos conditions par famille ou par catégorie :
le délai après la livraison pour un retour de taille, de couleur ou de changement d'avis, l'échange
possible ou non, la vente finale (maillots, sous-vêtements, boucles d'oreilles) et le texte montré
au client. Une catégorie sans conditions prend celles de la catégorie au-dessus. Ce sont des
conditions commerciales de la boutique : un article défectueux, abîmé, qui n'est pas le bon ou
jamais reçu est toujours pris en charge, et ce que le fournisseur accepte reste affiché à part dans
Commandes. Sans aucune condition enregistrée, rien n'est refusé d'office : vous décidez au cas par
cas.

Le client peut demander une autre taille ou couleur du même article. Dans Commandes, acceptez avec
« échange » : la nouvelle taille se commande à la main chez le fournisseur, selon son stock ; s'il
ne l'a plus, proposez un remboursement. Une fois le retour accepté, renseignez le colis retour
(transporteur, suivi, lien de l'étiquette si le fournisseur en donne une) et cochez « reçu » à
l'arrivée : le client le voit sur sa commande.

Le calculateur de Prix compte aussi la douane (en pourcentage des marchandises et du port), les
frais d'importation et la publicité par vente. Laissez-les à zéro quand ils ne s'appliquent pas :
aucun taux de douane n'est deviné.

## Recevoir les webhooks Syncee

1. Dans *Settings > Developer > Webhooks* de Syncee, ajoutez l'adresse
   `https://<votre-api>/api/v1/webhooks/syncee` (https, joignable depuis Internet) avec les sujets
   `product.created`, `product.updated`, `product.deleted`, `order.paid` et `order.fulfilled`.
2. Copiez la clé de la page *HMAC key* des réglages du compte Syncee dans `SYNCEE_HMAC_KEY` sur le
   serveur. Sans elle, chaque webhook est refusé (401).
3. *Send test event* doit répondre `{"status": "IGNORED"}` : la signature est bonne.

Ce que fait la route :

- La signature `X-Webhook-Signature` (HMAC-SHA256 en base64 du corps brut) est vérifiée en temps
  constant ; un appel mal signé ne change rien.
- Chaque `X-Webhook-Id` n'est traité qu'une fois (table `webhook_events`) : un renvoi est ignoré.
  Seuls l'identifiant de la commande ou du produit y sont gardés, jamais l'adresse du client.
- L'événement dit seulement ce qui a changé : la commande ou le produit est relu chez Syncee. Un
  événement arrivé en retard ou dans le désordre ne peut donc pas remettre un état plus ancien.
- Commande payée ou expédiée : son statut et ses colis sont mis à jour, et le client reçoit le
  courriel d'expédition, comme avec la lecture planifiée.
- Produit créé ou modifié : ses variantes (prix, stock) sont mises à jour ; une variante disparue
  passe en rupture. Produit retiré : toutes ses variantes passent en rupture.
- Syncee injoignable pendant la relecture : la route répond 503 et Syncee renvoie l'événement plus
  tard. La lecture planifiée des commandes et des catalogues continue de tourner en secours.

**Rotation de la clé HMAC** : en créer une nouvelle sur Syncee remplace l'ancienne aussitôt.
Mettez-la le même jour dans `SYNCEE_HMAC_KEY` et redémarrez l'API ; entre-temps les webhooks sont
refusés puis renvoyés par Syncee.
## Changer ou retirer le jeton Syncee

- **Rotation** : générez un nouveau jeton dans *Settings > Developer* ; l'ancien cesse aussitôt de
  fonctionner. Remplacez-le tout de suite dans *Admin > Fournisseurs* ou dans `SYNCEE_API_TOKEN`,
  puis refaites *Tester la connexion*.
- **Révocation** : supprimez le jeton dans *Admin > Fournisseurs* et désactivez le fournisseur. Une
  boutique déconnectée sur syncee.com ne peut plus être reconnectée : il faudrait en créer une autre.
- Un jeton qui a pu fuiter se remplace immédiatement, même sans preuve d'usage.
