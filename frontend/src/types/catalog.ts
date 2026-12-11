export type Currency = "CAD" | "USD";

export interface Variant {
  id: number;
  sku: string;
  name: string;
  texture: string | null;
  length_inches: number | null;
  color: string | null;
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
  images: { url: string; alt_text: string }[];
  videos: { url: string; alt_text: string }[];
  variants: Variant[];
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
