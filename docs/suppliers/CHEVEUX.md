# Fournisseurs de cheveux : perruques, lace, mèches

**État : aucun fournisseur de cheveux n'est vérifié ni connecté.** Ce tableau reprend ce que chaque
fournisseur publie sur son site, lu le 2026-12-21. Rien n'a été confirmé par un contrat, un compte ou
une commande. Aucun n'a d'API publique : les commandes se passent à la main (mode manuel).

| Fournisseur | Livre (annoncé) | Ce qui est publié | À votre marque (annoncé) |
| --- | --- | --- | --- |
| [JAZZWIGS](https://jazzwigs.com/pages/wholesale-hair-program) | **Canada et États-Unis**, 3 à 5 jours ouvrés après l'envoi | Mèches vietnamiennes brutes et cambodgiennes vierges, blond #613, closures HD 2x6 à 7x7, frontals 13x4 et 13x6, perruques HD lace et sur mesure, extensions. Dès un article. Envoi sous 24 à 48 h si en stock. Droits et douane à la charge du destinataire | Emballage neutre, adresse de l'usine masquable ; boîtes au logo, sacs en satin, étiquettes, cartes pour les acheteurs de gros réguliers, sur devis |
| [Dropship Beauty](https://www.dropshipbeauty.com/) | **États-Unis seulement** | Plus de 1 000 références (mèches, perruques, extensions à clips, cheveux à tresser), entrepôt d'Atlanta, envoi le jour même avant midi, 6,95 $ US le port. Application Shopify 19,99 $ US par mois | Sans nom ni bordereau du fournisseur ; étiquettes et bandes de mèches à votre logo (175 $ US), sacs, bonnets en satin |
| [Private Label Extensions](https://www.privatelabelextensions.com/pages/dropshipping-hair-extensions) | **États-Unis** (seul pays cité) | Société sœur de Dropship Beauty, même entrepôt. Perruques lace 13x4 (108 à 190 $ US), mèches dès 44 $ US, closures, frontals HD, sans colle, U part, V part. Retours sous 30 jours | Ni nom ni coordonnées du fournisseur ; vous envoyez votre logo et votre emballage |
| [Helene Hair](https://helenehair.com/dropshippers/) | Non publié | Perruques lace 13x6, 13x4x1 et 13x4, toppers, compléments pour hommes, closures HD, extensions, synthétiques. Dropshipping des commandes admissibles, selon le modèle et la destination | Expédition neutre ; boîtes en soie ou magnétiques, sacs, étiquettes, cartes, 10 à 15 jours ouvrés ([page](https://helenehair.com/private-label/)) |
| [Newtimes Hair](https://www.newtimeshair.com/) | Non publié | Fabricant de compléments capillaires, toppers et perruques ; bureaux en Floride et en Californie ; programme de dropshipping annoncé, 299 $ US d'acompte pour qui veut surtout des photos. Site refusé à la lecture automatique : relevé par une recherche | Non vérifié |

**Pour le lancement au Canada, seul JAZZWIGS annonce livrer les deux pays.** Dropship Beauty et
Private Label Extensions ne livrent que les États-Unis. Pour Helene Hair et Newtimes Hair, il faut
le demander.

`flask seed-hair` crée ces cinq fiches, fournisseur désactivé et « Non vérifié », avec leurs options
d'emballage « annoncées ». Il ne remplace jamais ce que vous avez saisi.

## À demander à chacun

1. Livrez-vous au Canada et aux États-Unis ? Depuis quel entrepôt, avec quel transporteur, à quel prix
   et en combien de jours ?
2. Au Canada, qui paie les droits et taxes ? Pouvez-vous expédier droits acquittés (DDP) ?
3. Origine et qualité des cheveux (vierges, Remy, brutes), densité, poids des mèches, type de lace
   (transparente, HD) : avez-vous une fiche par article ?
4. Expédiez-vous sans votre nom ni facture dans le colis ? Pouvez-vous mettre notre emballage, nos
   cartes et nos étiquettes ? Minimum, prix et délai ?
5. Retours et défauts : délai, qui paie le retour, que faire d'une perruque essayée ?
6. Avez-vous un fichier de prix et de stock (CSV) ou une API ? Comment passer et suivre une commande ?
7. Pouvez-vous envoyer un échantillon avant la mise en vente ?

## Mettre en vente

1. Dans *Admin › Fournisseurs*, ouvrez la fiche, notez ce que le fournisseur confirme par écrit, puis
   choisissez son statut.
2. Ajoutez ses articles à la main ou par un fichier de prix (CSV ou JSON) sur sa page.
3. Activez-le. Chaque commande payée apparaît dans *Commandes* : passez-la chez lui, puis notez son
   numéro et le suivi.
