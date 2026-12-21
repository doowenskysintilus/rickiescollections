# Emballage, cartes et assemblage par fournisseur

Pages lues le 2026-12-18. Ce document distingue trois choses :

- **Annoncé** : écrit sur le site du fournisseur. À confirmer avant toute vente.
- **Confirmé** : écrit par le fournisseur à notre attention (courriel, contrat). Seul ce statut peut
  être vendu. À ce jour, **aucune capacité n'est confirmée**.
- **Non vérifié** : le site n'en parle pas, ou il n'a pas pu être lu. Ce n'est pas un refus.

**Aucun fournisseur ne dit assembler plusieurs produits dans un coffret.** Aucun coffret physique ne
peut donc être mis en vente pour le moment. Les ensembles virtuels (un envoi par fournisseur)
fonctionnent.

## Ce que les sites annoncent

| Fournisseur | Annoncé | Minimum | Frais | Choix de l'emballage | Source |
| --- | --- | --- | --- | --- | --- |
| Branvas | logo, boîte cadeau, colis extérieur au logo, carte de remerciement, encarts (VIP, 149 $ US/mois), expédition sans leur nom | aucun | compris dans l'abonnement ; aucun prix à l'unité publié | réglage du compte, pas d'API trouvée | <https://branvas.com/>, <https://branvas.com/pricing> |
| MYNSU | boîtes au logo (7 modèles), nos cartes glissées dans le colis, expédition sans leur nom | 10 par couleur ; 1 000 pour un modèle sur mesure | 4,99 à 6,99 $ US la boîte, 49,99 $ US de mise en place par modèle et par série, 1,99 $ US d'emballage par commande ; frais des cartes non publiés | l'API publiée accepte un emballage personnalisé avec le SKU de la boîte ; notre connecteur ne l'envoie pas | <https://mynsujewelry.com/pages/custom-packaging>, <https://mynsujewelry.com/pages/partner-program-facts>, <https://api.mynsujewelry.com/trade/openapi.json> |
| JAZZWIGS (lu le 2026-12-21) | emballage neutre, boîtes au logo, sacs en satin, étiquettes, cartes | sur devis, acheteurs de gros réguliers | non publiés | sur devis | <https://jazzwigs.com/pages/wholesale-hair-program> |
| Dropship Beauty (lu le 2026-12-21) | sans leur nom, étiquettes et bandes de mèches, sacs, bonnets en satin | non publié | 175 $ US les étiquettes, sacs dès 175 $ US, bonnets dès 195 $ US | maquette validée avant impression | <https://www.dropshipbeauty.com/> |
| Private Label Extensions (lu le 2026-12-21) | sans leur nom, votre emballage et votre logo | non publié | non publiés | vous fournissez l'emballage | <https://www.privatelabelextensions.com/pages/dropshipping-hair-extensions> |
| Helene Hair (lu le 2026-12-21) | expédition neutre, boîtes en soie ou magnétiques, sacs, étiquettes, cartes | sur devis | non publiés ; logo simple offert à la 1re commande | 10 à 15 jours ouvrés après accord | <https://helenehair.com/private-label/> |
| CJdropshipping | logo, colis extérieur personnalisé | 1 | non publiés | relié au produit dans leur portail ; aucun champ dans la création de commande | <https://cjdropshipping.com/customPackaging> |

Autres délais publiés : Branvas, 3 à 5 jours de plus pour la première production ; MYNSU, 10 à 15 jours
après l'accord sur la maquette. MYNSU : cuir synthétique et coque en plastique ; bordeaux, champagne,
marine, vert foncé, brun.

## Rien de vérifié

| Fournisseur | Raison |
| --- | --- |
| Merryshine | site illisible (certificat invalide) |
| Beauty Dropshipping | site sans réponse |
| Cosmetic Wholesale | son site ne parle d'aucun emballage |
| Jubilee | pas de site à lui, seulement sa page de l'App Store Shopify |
| Newtimes Hair | site refusé à la lecture automatique |

Pour tous les fournisseurs, y compris les trois du premier tableau, restent non vérifiés : assemblage
de coffrets, regroupement de produits de plusieurs catégories et gravure.

## À demander à chaque fournisseur

Envoyer ces questions à Branvas, Merryshine, MYNSU, CJdropshipping, Cosmetic Wholesale, Beauty
Dropshipping, Jubilee et à tout nouveau fournisseur. Elles sont aussi dans sa fiche, section
« Emballage et assemblage ».

1. Assemblez-vous plusieurs produits dans un même colis ou coffret ?
2. Proposez-vous un emballage cadeau ?
3. Pouvez-vous mettre notre marque sur l'emballage ?
4. Pouvez-vous ajouter une carte avec un texte propre à chaque commande ?
5. Quels types de produits pouvez-vous regrouper, y compris ceux d'autres fournisseurs ?
6. Quelle est la quantité minimale pour chaque option ?
7. Quels sont les frais d'emballage, d'assemblage et de mise en place, et les délais ?
8. Votre API permet-elle de choisir l'emballage commande par commande ?

Un bijoutier qui assemble ses bijoux n'est pas supposé pouvoir emballer du maquillage ou des soins :
cocher seulement les types de produits écrits dans sa réponse.

## Enregistrer une réponse

Tableau de bord, Fournisseurs, fiche du fournisseur, « Emballage et assemblage » : choisir « Confirmé par
écrit », indiquer la preuve et sa date, le prix (0 si gratuit), les pays et les types de produits.
Tant qu'un de ces points manque, l'ensemble qui en dépend reste hors vente et la raison s'affiche.

`flask seed-packaging` enregistre les capacités annoncées ci-dessus. La commande ne modifie jamais une
ligne existante.
