export const AUDIENCES = { WOMEN: "Femme", MEN: "Homme", UNISEX: "Unisexe" } as const;

export const CONCENTRATIONS = {
  EXTRAIT: "Extrait de parfum",
  EAU_DE_PARFUM: "Eau de parfum",
  EAU_DE_TOILETTE: "Eau de toilette",
  EAU_DE_COLOGNE: "Eau de Cologne",
  BODY_MIST: "Brume pour le corps",
  HAIR_MIST: "Brume pour les cheveux",
  SCENTED_SPRAY: "Spray parfumé",
  SCENTED_DEODORANT: "Déodorant parfumé",
} as const;

export const FAMILIES = {
  FLORAL: "Florale",
  FRUITY: "Fruitée",
  WOODY: "Boisée",
  FRESH: "Fraîche",
  SPICY: "Épicée",
  ORIENTAL: "Orientale",
  GOURMAND: "Gourmande",
} as const;

export const INTENSITIES = { LIGHT: "Légère", MODERATE: "Modérée", STRONG: "Forte" } as const;

export const OCCASIONS = {
  DAILY: "Tous les jours",
  WORK: "Travail",
  EVENING: "Soirée",
  SPECIAL: "Grande occasion",
} as const;

export const SEASONS = {
  SPRING: "Printemps",
  SUMMER: "Été",
  AUTUMN: "Automne",
  WINTER: "Hiver",
} as const;

// null or an empty list: the brand or the supplier did not say.
export interface Fragrance {
  audience: keyof typeof AUDIENCES | null;
  concentration: keyof typeof CONCENTRATIONS | null;
  family: keyof typeof FAMILIES | null;
  intensity: keyof typeof INTENSITIES | null;
  top_notes: string[];
  heart_notes: string[];
  base_notes: string[];
  occasions: (keyof typeof OCCASIONS)[];
  seasons: (keyof typeof SEASONS)[];
}
