"""English texts of the demonstration products."""

NOTICE_EN = "Fictional demonstration item: it is not for sale and will not be shipped."

# French title -> English title and description, for the English site.
ENGLISH = {
    "Perruque lace front Soie": (
        "Silk Lace Front Wig",
        "Straight lace front wig.",
    ),
    "Mèches ondulées naturelles": (
        "Natural Wavy Extensions",
        "Wavy human hair extensions.",
    ),
    "Perruque bouclée Nuit": (
        "Night Curly Wig",
        "Short curly wig.",
    ),
    "Huile capillaire Éclat": (
        "Radiance Hair Oil",
        "Hair oil for dry lengths.",
    ),
    "Perruque longue Flamme": (
        "Flame Long Wig",
        "Long, full synthetic wig in bright colors. Adjustable cap.",
    ),
    "Mèches bouclées Rive": (
        "Shore Curly Extensions",
        "Pack of curly synthetic extensions that add length and volume.",
    ),
    "Mèches à tresser Atelier": (
        "Studio Braiding Hair",
        "Straight synthetic hair, easy to separate, for braids and cornrows.",
    ),
    "Shampoing Douceur": (
        "Gentle Shampoo",
        "Shampoo for all hair types and for wigs.",
    ),
    "Sérum pour les pointes": (
        "Serum for Dry Ends",
        "Small bottle of serum to apply to dry lengths.",
    ),
    "Brosse démêlante": (
        "Detangling Brush",
        "Brush with a handle to detangle long hair and extensions without pulling.",
    ),
    "Collier Guirlande doré": (
        "Golden Garland Necklace",
        "Necklace of small golden flowers, closed with a ribbon.",
    ),
    "Collier Médailles": (
        "Medallion Necklace",
        "Necklace of colored beads with medallions.",
    ),
    "Jonc fin émaillé": (
        "Slim Enamel Bangle",
        "Slim bangle with colored patterns.",
    ),
    "Bracelet Maille dorée": (
        "Golden Mesh Bracelet",
        "Wide bracelet in textured golden mesh.",
    ),
    "Bague Rosace perlée": (
        "Beaded Rosette Ring",
        "Rosette ring of purple beads.",
    ),
    "Anneaux ovales duo": (
        "Oval Hoops Duo",
        "Oval hoops, one golden pair and one silver-colored pair.",
    ),
    "Pendentif Hirondelle": (
        "Swallow Pendant",
        "Fine chain with a small bird in flight.",
    ),
    "Collier Croissant": (
        "Crescent Necklace",
        "Necklace of metallic beads with a crescent pendant.",
    ),
    "Collier Torsade et goutte": (
        "Twist and Drop Necklace",
        "Braided necklace finished with a drop-shaped stone.",
    ),
    "Chevalière Cornaline": (
        "Carnelian Signet Ring",
        "Signet ring with an engraved orange-red stone and a chiselled setting.",
    ),
    "Bracelet torsadé": (
        "Twisted Bracelet",
        "Twisted bracelet inspired by antique jewelry.",
    ),
    "Jonc gravé": (
        "Engraved Bangle",
        "Solid bangle with an engraved pattern.",
    ),
    "Boucles Disques ciselés": (
        "Chiselled Disc Earrings",
        "Large round earrings with a chiselled pattern.",
    ),
    "Boucles Spirale": (
        "Spiral Earrings",
        "Drop earrings with openwork scrolls.",
    ),
    "Pendentif Médaillon": (
        "Medallion Pendant",
        "Openwork pendant with a figure in relief.",
    ),
    "Pendentif Marteau": (
        "Hammer Pendant",
        "Hammer-shaped pendant with a Nordic pattern.",
    ),
    "Coffret à bijoux Écrin": (
        "Keepsake Jewelry Box",
        "Small lidded box for rings and earrings.",
    ),
    "Bracelet Perles nacrées": (
        "Pearly Bead Bracelet",
        "Bracelet of pearly beads in warm tones.",
    ),
}

# The paragraphs every demonstration description shares.
PARAGRAPHS = {
    "Article fictif de démonstration : il n'est pas en vente et ne sera pas expédié.": NOTICE_EN,
    "Matière non vérifiée : le classement dans cette catégorie sert seulement à présenter "
    "la boutique et ne constitue aucune garantie sur le métal.": (
        "Unverified material: this category only serves to present the shop and gives no "
        "guarantee about the metal."
    ),
    "Entretien : Lavez à l'eau froide avec un shampoing doux, laissez sécher à l'air sur un "
    "support et démêlez des pointes vers la base.": (
        "Care: wash in cold water with a gentle shampoo, air dry on a stand and detangle from "
        "the ends up."
    ),
    "Entretien : Démêlez avec un peigne à dents larges, évitez la chaleur forte et rangez à "
    "plat.": "Care: detangle with a wide-tooth comb, avoid high heat and store flat.",
    "Entretien : Conservez à l'abri de la chaleur. Faites un essai sur une petite zone avant "
    "usage.": "Care: keep away from heat. Test on a small area before use.",
    "Entretien : Nettoyez à l'eau tiède savonneuse et laissez sécher complètement.": (
        "Care: clean with warm soapy water and let dry completely."
    ),
    "Entretien : Rangez à l'abri de l'humidité, évitez parfums et produits ménagers, essuyez "
    "avec un chiffon doux.": (
        "Care: store away from moisture, avoid perfume and household products, wipe with a soft "
        "cloth."
    ),
}


def english_description(title: str, french: str) -> str:
    """The summary, then each shared paragraph and the photo credits, in the same order."""

    parts = [ENGLISH[title][1]]
    for paragraph in french.split("\n\n"):
        if paragraph in PARAGRAPHS:
            parts.append(PARAGRAPHS[paragraph])
        elif paragraph.startswith("Photos : "):
            credit = paragraph.removeprefix("Photos : ").replace("domaine public", "public domain")
            parts.append("Photos: " + credit.replace("auteur inconnu", "unknown author"))
    return "\n\n".join(parts)
