import type { PRODUCT_TYPES } from "@/types/catalog";
import type { Fashion } from "@/types/fashion";
import type { Fragrance } from "@/types/fragrance";

export interface AdminProductRow {
  id: number;
  title: string;
  status: string;
  product_type: keyof typeof PRODUCT_TYPES;
  brand: string;
  image: string | null;
  media_count: number;
}

export interface AdminProduct {
  id: number;
  title: string;
  slug: string;
  description: string;
  title_en: string | null;
  description_en: string | null;
  product_type: string;
  status: string;
  publication_violations: string[];
  /** The short texts of the page, with their English when it is known or typed. */
  english: { text: string; kind: string; english: string | null }[];
  /** A category the shop created itself: its English name is typed here. */
  category_to_name: { name: string; name_en: string | null } | null;
  fragrance: Fragrance | null;
  fashion: Fashion | null;
  media: {
    id: number;
    url: string;
    kind: "IMAGE" | "VIDEO";
    alt_text: string;
    color: string | null;
  }[];
  stored_variants: {
    id: number;
    sku: string;
    name: string;
    price: string;
    other_price: string | null;
    currency: string;
    volume_ml: string | null;
    gtin: string | null;
    weight_g: number | null;
    length_mm: number | null;
    width_mm: number | null;
    height_mm: number | null;
    texture: string | null;
    length_inches: number | null;
    color: string | null;
    attributes: Partial<Record<string, string>>;
    offers: { id: number; supplier: string; stock: number; editable: boolean }[];
  }[];
}
