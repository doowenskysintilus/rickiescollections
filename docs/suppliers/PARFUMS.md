# Fournisseurs de parfums

**État : aucun fournisseur de parfums n'est vérifié ni connecté.** Ce tableau reprend ce que chaque
fournisseur, ou un tiers nommé, publie. Rien n'a été confirmé par un contrat, un compte ou un appel
d'API réel. Informations relevées le 2026-12-18.

| Fournisseur | Ce qui est publié | À demander |
| --- | --- | --- |
| [DropFragrance](DROPFRAGRANCE.md) | Dropshipping avec livraison directe au client ; API documentée pour le catalogue et l'envoi de commande ; webhooks et export CSV annoncés, mais absents de la [documentation](https://www.dropfragrance.com/fr/docs) ; deux formules affichées, 49 € et 499 € + 19 € | Livraison au Canada, retours, autorisation de revente des marques |
| [FragranceX](https://www.fragrancex.com/) | Site non lu, il refuse la lecture automatique. API et dropshipping connus seulement par Flxpoint et Order Desk | Tout, dont la livraison au Canada |
| [South Beach Perfumes](https://www.southbeachperfumes.com/) | Vente au détail, stock en Floride, préparation annoncée en 1 à 2 jours ouvrés | Existence d'un programme de dropshipping (aucun trouvé, ni API) |
| [The Perfume Haus](https://www.theperfumehaus.com/) | Prix en livres sterling ; le Canada est absent de sa liste de régions | Existence d'un programme de dropshipping (aucun trouvé, ni API) |
| [Jubilee](JUBILEE.md) | Entrepôts aux États-Unis et au Canada ; à partir de 39,99 $ US par mois ; aucune API publique | Présence de parfums au catalogue |
| [CJdropshipping](https://cjdropshipping.com/) | API documentée ([documentation](https://developers.cjdropshipping.com/en/api/api2/api/product.html)), en-tête `CJ-Access-Token` | Parfums conformes, transport des liquides, livraison au Canada |

`flask seed-fragrance` crée ces fiches, fournisseur désactivé et « Non vérifié ». Il ne modifie jamais
une fiche existante.

## Vérifier un fournisseur

Dans *Admin > Fournisseurs*, ouvrez la fiche, complétez ce qu'il confirme, puis décidez du statut.

| Statut | Effet |
| --- | --- |
| Non vérifié, en cours de vérification | Aucun parfum de ce fournisseur ne peut être mis en vente |
| Vérifié, vérifié avec API documentée, vérifié avec gestion à la main | Preuve obligatoire (contrat, courriel, facture). « API documentée » demande aussi l'adresse de la documentation, et ne veut pas dire « connecté » |
| Inactif, refusé | Fournisseur désactivé ; les produits qui ne dépendent que de lui quittent la vente |

Un fournisseur vérifié ne suffit pas : il faut aussi l'autorisation de la marque (ci-dessous), la fiche
de conformité cosmétique et l'approbation du transport, saisie dans la section *Transport* de la
fiche du parfum à partir de la réponse écrite du fournisseur.

## Marques

- **Marque existante** (Dior, Chanel, YSL et autres) : dans *Admin > Marques*, ajoutez-la avec le fournisseur
  qui la distribue. Une autorisation « À vérifier » est créée pour chaque pays livré choisi. La vente
  demande un justificatif vérifié pour chaque fournisseur et chaque pays : lettre de distribution,
  contrat ou facture d'origine.
- **Notre marque** : réservé aux produits fabriqués pour la boutique. Les services d'emballage (flacon,
  bouchon, étiquette, boîte, carte, stockage) se confirment sur la fiche du fournisseur : voir
  [PACKAGING.md](PACKAGING.md).

## Coffrets

Les coffrets se créent dans *Admin > Ensembles*, comme les autres lots.

- Coffret assemblé : le fournisseur assembleur doit avoir confirmé par écrit l'assemblage pour les
  parfums (*Emballage* sur sa fiche), avec son coût, sa quantité minimale (1 s'il n'y en a pas) et son
  délai de préparation. Le transport de chaque parfum doit être approuvé chez cet assembleur.
- Lot virtuel : chaque article part de son propre fournisseur, en colis séparés. Le client en est
  averti ; ce n'est jamais présenté comme un coffret assemblé.

## Questions à envoyer

- Êtes-vous distributeur autorisé de ces marques ? Pouvez-vous fournir une preuve d'origine par lot ?
- Dans quels pays avons-nous le droit de revendre chaque marque ?
- Livrez-vous des parfums au Canada et aux États-Unis ? Avec quel transporteur, et à quel tarif ?
- Fournissez-vous la fiche de sécurité, la liste INCI et la classification pour le transport ?
- Quelles sont vos conditions pour un flacon cassé, une erreur, un colis perdu ou un retour ?
- Assemblez-vous plusieurs articles dans un même colis ? Pour quels produits, à quel coût, avec
  quelle quantité minimale et quel délai ?
- Votre API a-t-elle un mode de test ? Une référence évite-t-elle les commandes en double ?

## Mettre un parfum en vente

Chaque étape bloque la vente tant qu'elle manque ; la fiche du produit dit laquelle.

1. Fournisseur vérifié, avec sa preuve (*Admin > Fournisseurs*).
2. Marque autorisée pour ce fournisseur et chaque pays livré (*Admin > Marques*).
3. Produit de type Parfum, photo, modèle (contenance, mesures du colis) et source fournisseur.
4. Fiche du parfum : seulement ce que la marque ou le fournisseur indique.
5. Fiche de conformité cosmétique (INCI, marchés).
6. Transport approuvé par article fournisseur, avec la preuve écrite : pays, provinces exclues,
   transporteurs.
7. Prix vérifié dans *Admin > Prix* (marge minimale de 10 % sur chaque vente).
8. *Mise en vente* sur la fiche.

## Où sont les données

La spécification proposait dix-sept tables `Fragrance*`. Elles auraient doublé des tables déjà là ;
chaque rôle est tenu par une table existante :

| Rôle | Table |
| --- | --- |
| Catégories, familles de rayon | `categories` (graine `flask seed-fragrance`) |
| Marques et autorisations | `brands`, `brand_authorizations` |
| Produit, modèles, contenance | `products` (type `FRAGRANCE`), `product_variants.volume_ml` |
| Notes, famille olfactive, public | `fragrance_profiles` |
| Fournisseurs, accès, synchronisation | `suppliers`, `supplier_profiles`, `supplier_credentials` (chiffrées), `supplier_sync_logs` |
| Articles et stock fournisseur | `supplier_products`, `supplier_offers` |
| Restrictions de transport | `shipping_reviews`, `shipments.compliance_note` |
| Documents de conformité | `cosmetic_profiles`, `cosmetic_documents`, `cosmetic_market_reviews` |
| Coffrets et emballages | `bundles`, `bundle_items`, `supplier_packaging_options` |
| Commandes, colis, retours, avis | `orders`, `supplier_orders`, `shipments`, `return_requests`, `product_reviews` |

## Tests

`backend/tests/test_fragrance_scenarios.py` joue les dix scénarios de la spécification : un parfum ;
plusieurs parfums d'un fournisseur ; deux fournisseurs ; coffret physique ; coffret virtuel ;
fournisseur indisponible (délai dépassé, jamais renvoyé ; fournisseur désactivé) ; rupture après
paiement ; destination non autorisée ; transporteur hors approbation ; colis séparés. Les autres
fichiers `test_fragrance*.py`, `test_shipping.py`, `test_perfume_sets.py`, `test_prices.py` et
`test_supplier_files.py` couvrent la fiche, la recherche, les avis, le transport, les coffrets, les
marges et l'import. Fournisseurs et Stripe y sont simulés : aucun achat réel, aucune clé de production.

## Limites connues

- Aucun fournisseur de parfums n'est connecté : le connecteur DropFragrance attend un compte et un
  test réel.
- Recherche par notes, produits proches et tableau de bord lisent les fiches en mémoire : à déplacer
  en SQL au-delà de quelques milliers de parfums (commentaires `shortcut:` dans le code).
- Le réglage `RATE_LIMIT_DEFAULTS` n'est appliqué à aucune route. Seules certaines routes ont leur
  propre limite (connexion, inscription, photo, avis). Une limite globale par adresse IP briderait
  toute la boutique, car les pages appellent l'API depuis le serveur Next : il faut d'abord lui faire
  transmettre l'adresse du client.
- Les remboursements restent faits à la main dans Stripe.
