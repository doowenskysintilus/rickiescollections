// Material lines offered in the admin form.
export const COMPOSITION_ROWS = 6;

export const FASHION_TYPES = ["APPAREL", "FOOTWEAR", "BAG", "FASHION_ACCESSORY"] as const;

export const FASHION_AUDIENCES = {
  WOMEN: "Femme",
  MEN: "Homme",
  UNISEX: "Unisexe",
  GIRLS: "Fille",
  BOYS: "Garçon",
  BABY: "Bébé",
} as const;

export const MATERIALS = {
  COTTON: "Coton",
  ORGANIC_COTTON: "Coton biologique",
  POLYESTER: "Polyester",
  RECYCLED_POLYESTER: "Polyester recyclé",
  LINEN: "Lin",
  WOOL: "Laine",
  CASHMERE: "Cachemire",
  SILK: "Soie",
  VISCOSE: "Viscose",
  ELASTANE: "Élasthanne",
  NYLON: "Nylon",
  ACRYLIC: "Acrylique",
  DENIM: "Denim",
  GENUINE_LEATHER: "Cuir véritable",
  SUEDE: "Daim",
  NUBUCK: "Nubuck",
  SYNTHETIC_LEATHER: "Cuir synthétique (similicuir)",
  TEXTILE: "Textile",
  MESH: "Mesh",
  CANVAS: "Toile",
  RUBBER: "Caoutchouc",
  SYNTHETIC: "Matière synthétique",
  RECYCLED: "Matière recyclée",
  METAL: "Métal",
  OTHER: "Autre",
} as const;

export const FITS = {
  SLIM: "Ajustée",
  REGULAR: "Classique",
  RELAXED: "Ample",
  OVERSIZED: "Oversize",
} as const;

export const SIZE_SYSTEMS = {
  ALPHA: "Lettres (XS à XXXL)",
  NUMERIC: "Tailles numériques",
  EU: "Européen (EU)",
  US: "Américain (US)",
  UK: "Britannique (UK)",
  BRAND: "Tailles propres à la marque",
} as const;

export const FASHION_SEASONS = {
  SPRING: "Printemps",
  SUMMER: "Été",
  AUTUMN: "Automne",
  WINTER: "Hiver",
} as const;

export interface CompositionLine {
  part: string;
  material: keyof typeof MATERIALS;
  percent: number | null;
}

// null, "" or an empty list: the brand or the supplier did not say.
export interface Fashion {
  audience: keyof typeof FASHION_AUDIENCES | null;
  composition: CompositionLine[];
  source: string | null;
  origin_country: string | null;
  care: string;
  fit: keyof typeof FITS | null;
  size_system: keyof typeof SIZE_SYSTEMS | null;
  seasons: (keyof typeof FASHION_SEASONS)[];
  closure: string | null;
  compartments: number | null;
  strap_drop_mm: number | null;
}

// Size lines offered in the admin form.
export const GUIDE_ROWS = 12;

// What a brand may give for each size; a column it does not give stays empty.
export const GUIDE_COLUMNS = [
  ["eu", "EU"],
  ["us", "US"],
  ["uk", "UK"],
  ["chest_cm", "Poitrine (cm)"],
  ["waist_cm", "Tour de taille (cm)"],
  ["hips_cm", "Hanches (cm)"],
  ["inseam_cm", "Entrejambe (cm)"],
  ["foot_cm", "Longueur du pied (cm)"],
] as const;

export type GuideColumn = (typeof GUIDE_COLUMNS)[number][0];
export type SizeRow = { size: string } & Partial<Record<GuideColumn, string>>;

/** One brand's guide for one category, exactly as the brand publishes it. */
export interface SizeGuide {
  category: string;
  size_system: keyof typeof SIZE_SYSTEMS;
  source: string;
  rows: SizeRow[];
  notes: string;
  notes_en: string | null;
}

export interface StoredSizeGuide extends SizeGuide {
  id: number;
  brand_id: number;
  category_id: number;
  brand: string;
}

/** The Mode departments: the shop query behind each, and the category families it lists. */
export const DEPARTMENTS: Record<
  string,
  { title: string; query: Record<string, string>; families: string[] }
> = {
  femme: { title: "Femme", query: { category: "mode", gender: "WOMEN" }, families: ["mode-femme", "chaussures-femme"] },
  homme: { title: "Homme", query: { category: "mode", gender: "MEN" }, families: ["mode-homme", "chaussures-homme"] },
  unisexe: { title: "Unisexe", query: { category: "mode", gender: "UNISEX" }, families: ["mode-unisexe"] },
  enfant: { title: "Enfant", query: { category: "mode-enfant" }, families: ["mode-enfant"] },
  chaussures: { title: "Chaussures", query: { type: "FOOTWEAR" }, families: ["chaussures-femme", "chaussures-homme"] },
  sacs: { title: "Sacs", query: { type: "BAG" }, families: ["sacs"] },
  accessoires: { title: "Accessoires", query: { type: "FASHION_ACCESSORY" }, families: ["accessoires-mode"] },
};

// Suggestions only: a size is matched as the supplier writes it.
export const SIZE_HINTS = ["XXS", "XS", "S", "M", "L", "XL", "XXL", "3XL", ...Array.from({ length: 14 }, (_, i) => String(34 + i))];

export function isFashion(type: string): boolean {
  return (FASHION_TYPES as readonly string[]).includes(type);
}
