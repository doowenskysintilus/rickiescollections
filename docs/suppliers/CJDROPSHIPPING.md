# CJdropshipping

**État : connecteur écrit et testé avec des réponses simulées. Aucun appel réel n'a été fait.** Le
tableau de bord n'affiche « Connexion vérifiée » qu'après un test réussi avec votre clé.

Source : <https://developers.cjdropshipping.com/en/api/api2/> (pages *auth*, *shopping* et *product*), lue le
2026-12-19.

## Ce que l'API documente

| Sujet | Documentation |
| --- | --- |
| Accès | Clé API (*My CJ > API*) échangée contre un jeton (`CJ-Access-Token`), valable 180 jours |
| Commande | `POST /shopping/order/createOrderV2` : créée non payée si `payType` est absent ; le même `orderNumber` renvoie la commande existante |
| Paiement | Dans le portail CJ, ou par l'API sur le solde du compte (non utilisé ici) |
| État et suivi | `GET /shopping/order/getOrderDetail` : `orderStatus`, `trackNumber`, `logisticName`, `trackingUrl` |
| Mode de test | `isSandbox: 1` : ni débit, ni transport, ni préparation |
| Limites | 1 requête par seconde au niveau 0 ou 1, davantage selon le niveau du compte |

## Ce que fait le connecteur

- **Test de connexion** : il demande un jeton. Cela prouve la clé, pas que le solde ou les commandes
  sont prêts.
- **Commande** : il crée la commande chez CJ **sans la payer**. Rien n'est prélevé. Payez-la dans le
  portail CJ ; la note « non payée » reste sur la commande tant que ce n'est pas fait.
- Une commande restée sans réponse n'est jamais renvoyée automatiquement. Le bouton *Vérifier chez le
  fournisseur* la cherche. Comme la documentation ne dit pas si notre numéro est accepté pour la
  recherche, une commande non trouvée n'est jamais déclarée absente.
- **Suivi** : la synchronisation lit l'état et le numéro de suivi, et les courriels de colis partent
  comme pour les autres fournisseurs.
- **Catalogue** : il est trop grand pour être lu en entier. Entrez d'abord les produits CJ par
  *Importer un fichier de prix*, avec le SKU de variante CJ comme référence. Ensuite, la
  synchronisation lit chez CJ, pour ces SKU seulement, le prix (en USD) et le stock de l'entrepôt
  d'expédition (`CJ_FROM_COUNTRY`). CJ n'accepte qu'une requête par seconde au niveau de compte le
  plus bas : chaque synchronisation lit 15 SKU, ceux lus il y a le plus longtemps. Avec la
  synchronisation horaire, 100 SKU sont tous relus en 7 heures environ. Un SKU retiré par CJ passe
  en rupture.

## Configuration

1. Créez une clé dans *My CJ > API*. Copiez-la dans *Admin > Fournisseurs > CJdropshipping >
   Identifiants*, ou dans `CJ_API_KEY`. Elle est chiffrée et n'est jamais réaffichée.
2. Renseignez `CJ_FROM_COUNTRY` (pays d'expédition, par exemple `US` pour l'entrepôt américain) et
   `CJ_LOGISTIC_NAME` (le transporteur que donne le calcul de port de CJ pour vos produits et vos
   destinations). Sans ces deux valeurs, aucune commande n'est envoyée.
3. Pour un essai : `CJ_SANDBOX=true`, une commande de test, puis `CJ_SANDBOX=false`.
4. Activez le fournisseur et testez la connexion.

Pour renouveler la clé, créez-en une nouvelle chez CJ, enregistrez-la ici, puis supprimez l'ancienne
chez eux.

## Questions à poser

- Quels produits partent de l'entrepôt américain, vers le Canada et les États-Unis, avec quel délai ?
- Les parfums et autres liquides sont-ils acceptés par vos transporteurs vers ces deux pays ?
- `getOrderDetail` accepte-t-il notre `orderNumber` comme « custom order id » ?
