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

**Pas encore fait** : la réception des webhooks (le statut est lu à la demande) et l'ajout de
produits aux catalogues depuis l'application.

## Changer ou retirer le jeton Syncee

- **Rotation** : générez un nouveau jeton dans *Settings > Developer* ; l'ancien cesse aussitôt de
  fonctionner. Remplacez-le tout de suite dans *Admin > Fournisseurs* ou dans `SYNCEE_API_TOKEN`,
  puis refaites *Tester la connexion*.
- **Révocation** : supprimez le jeton dans *Admin > Fournisseurs* et désactivez le fournisseur. Une
  boutique déconnectée sur syncee.com ne peut plus être reconnectée : il faudrait en créer une autre.
- Un jeton qui a pu fuiter se remplace immédiatement, même sans preuve d'usage.
