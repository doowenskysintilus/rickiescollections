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
  EU: "Pointure européenne",
  US: "Pointure américaine",
  UK: "Pointure britannique",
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

export function isFashion(type: string): boolean {
  return (FASHION_TYPES as readonly string[]).includes(type);
}
