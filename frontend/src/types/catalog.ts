import type { Fashion, SizeGuide } from "@/types/fashion";
import type { Fragrance } from "@/types/fragrance";

export type Currency = "CAD" | "USD";

export interface Variant {
  id: number;
  sku: string;
  name: string;
  options_en: Record<string, string>;
  texture: string | null;
  length_inches: number | null;
  color: string | null;
  // Options, only as the manufacturer declares them; width: of a shoe.
  attributes: Partial<
    Record<"shade" | "finish" | "size" | "formulation" | "skin_tone" | "width", string>
  >;
  volume_ml: string | null;
  price: string;
  compare_at_price: string | null;
  currency: Currency;
  in_stock: boolean;
  destinations: string[];
}

export interface Product {
  id: number;
  title: string;
  slug: string;
  description: string;
  product_type: string;
  brand: { name: string; slug: string };
  category: { name: string; slug: string };
  images: { url: string; alt_text: string; color?: string | null }[];
  videos: { url: string; alt_text: string }[];
  variants: Variant[];
  cosmetic: {
    ingredients: string | null;
    country_of_manufacture: string | null;
    period_after_opening_months: number | null;
    approved_markets: string[];
  } | null;
  fragrance: Fragrance | null;
  fashion: Fashion | null;
  size_guide: SizeGuide | null;
  return_policy: ReturnTerms | null;
}

/** The shop's commercial return terms for the product's category. */
export interface ReturnTerms {
  return_days: number | null;
  exchange_allowed: boolean;
  final_sale: boolean;
  conditions: string;
}

export interface ProductPage {
  items: Product[];
  total: number;
}

export interface Brand {
  id: number;
  name: string;
  slug: string;
  description: string;
}

export interface Category {
  parent_id: number | null;
  id: number;
  name: string;
  slug: string;
}

export const PRODUCT_TYPES = {
  HUMAN_HAIR: "Cheveux naturels",
  SYNTHETIC_HAIR: "Cheveux synthétiques",
  HAIRCARE: "Soins capillaires",
  ACCESSORY: "Accessoires",
  STYLING_TOOL: "Appareils de coiffure",
  JEWELRY: "Bijoux",
  MAKEUP: "Maquillage",
  FRAGRANCE: "Parfums",
  APPAREL: "Vêtements",
  FOOTWEAR: "Chaussures",
  BAG: "Sacs et maroquinerie",
  FASHION_ACCESSORY: "Accessoires de mode",
} as const;
