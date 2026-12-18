# DropFragrance

**État : connecteur écrit et testé avec des réponses simulées. Aucun appel réel n'a été fait.** Le
tableau de bord n'affiche « Connexion vérifiée » qu'après un test réussi avec votre clé.

Source : <https://www.dropfragrance.com/fr/docs>, lue le 2026-12-18.

## Ce que l'API documente

| Sujet | Documentation |
| --- | --- |
| Accès | En-tête `X-API-Key`, formules PRO et BOUTIQUE seulement |
| Catalogue, prix, stock | `GET /api/v1/products` (200 articles par page, filtres `brand`, `category`, `country`, `in_stock`) |
| Commande | `POST /api/v1/orders` (`ean13`, quantité, adresse, `reseller_order_id`) |
| Limites | PRO : 1 000 requêtes par heure ; BOUTIQUE : illimité |
| Suivi, état ou annulation d'une commande, webhooks, export CSV, mode de test, retours | Rien |
| Livraison au Canada et aux États-Unis | Rien (exemples pour la France et la Belgique) |

## Ce que fait le connecteur

- Il lit le catalogue, les prix et les stocks, à la demande ou pendant la synchronisation horaire.
- Il ne lit que les marques reliées à ce fournisseur dans *Admin > Marques*.
- Le coût retenu est `drop_ttc`, le montant facturé dans l'exemple de commande publié. La documentation ne
  dit pas si la livraison est comprise : saisissez-la en créant le produit.
- Il demande les prix pour le Canada. Si la réponse concerne un autre pays, rien n'est enregistré.
- Une lecture incomplète est refusée, pour ne pas mettre à tort des articles en rupture.

**Les commandes se passent à la main** (*Admin > Commandes*). Sans protection contre les doublons ni moyen
de vérifier une commande restée sans réponse, un envoi automatique pourrait acheter deux fois. De plus,
l'adresse documentée n'a pas de province.

## Configuration

1. Obtenez les réponses aux questions ci-dessous avant de payer une formule.
2. Copiez la clé dans *Admin > Fournisseurs > DropFragrance > Identifiants*, ou dans
   `DROPFRAGRANCE_API_KEY`. Elle est chiffrée et n'est jamais réaffichée. Ne l'envoyez à personne.
3. Reliez vos marques au fournisseur, activez-le, testez la connexion, puis synchronisez.
4. Enregistrez un taux de change EUR vers CAD.

Pour renouveler la clé, créez-en une nouvelle chez DropFragrance, enregistrez-la ici, puis supprimez
l'ancienne chez eux : la supprimer ici ne la désactive pas.

## Questions à poser

- Livrez-vous au Canada et aux États-Unis ? À quel prix, et avec quel transporteur ?
- `drop_ttc` comprend-il la livraison ? Quelle TVA s'applique hors de l'Union européenne ?
- Comment transmettre la province d'une adresse canadienne ?
- Deux envois avec le même `reseller_order_id` créent-ils deux commandes ?
- Comment lire l'état, le suivi et l'annulation d'une commande ? Existe-t-il un mode de test ?
- Avez-vous le droit de revendre ces marques, et pouvons-nous les revendre au Canada ?
