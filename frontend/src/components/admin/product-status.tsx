const STATUS: Record<string, [string, string]> = {
  DRAFT: ["Brouillon", "badge-neutre"],
  PENDING_REVIEW: ["À vérifier", "badge-danger"],
  PUBLISHED: ["En vente", "badge-succes"],
  ARCHIVED: ["Archivé", "badge-neutre"],
};

export function ProductStatus({ status }: { status: string }) {
  const [label, tone] = STATUS[status] ?? [status, "badge-neutre"];
  return <span className={`badge ${tone}`}>{label}</span>;
}

// The API explains in English why a product cannot be sold.
const REASONS: [string, string][] = [
  ["English name", "Écrivez le nom en anglais (section Informations)."],
  ["The description must", "Écrivez la description en français et en anglais (section Informations)."],
  ["without an English version", "Traduisez les textes marqués « À traduire » (section Textes en anglais)."],
  ["category has no English", "Donnez le nom anglais de la catégorie (section Textes en anglais)."],
  ["size guide notes", "Complétez en anglais le conseil du guide des tailles (page Guides des tailles)."],
  ["return conditions", "Complétez en anglais les conditions de retour de la catégorie (page Conditions de retour)."],
  ["product image", "Ajoutez au moins une photo (une vidéo ne suffit pas)."],
  ["active variant is required", "Ajoutez au moins un modèle."],
  ["needs an offer", "Indiquez le stock et la livraison de chaque modèle."],
  ["destination countries", "Indiquez les pays de livraison."],
  ["Jewelry quality", "La qualité du bijou doit être vérifiée sur la page du fournisseur."],
  ["perfume supplier", "Le fournisseur du parfum doit être vérifié (page Fournisseurs)."],
  ["brand authorization", "La marque exige une autorisation vérifiée pour ce fournisseur et chaque pays livré (page Marques)."],
  ["transport of this perfume", "Le transport de ce parfum n’est pas encore approuvé."],
  [
    "osmetic",
    "La conformité cosmétique doit être complète et approuvée pour chaque pays de livraison.",
  ],
];

export const reasons = (violations: string[]) => [
  ...new Set(violations.map((v) => REASONS.find(([key]) => v.includes(key))?.[1] ?? v)),
];
