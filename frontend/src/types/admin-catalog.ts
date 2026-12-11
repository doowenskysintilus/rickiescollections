export interface AdminProductRow {
  id: number;
  title: string;
  status: string;
  brand: string;
  image: string | null;
  media_count: number;
}

export interface AdminProduct {
  id: number;
  title: string;
  slug: string;
  description: string;
  product_type: string;
  status: string;
  publication_violations: string[];
  media: { id: number; url: string; kind: "IMAGE" | "VIDEO"; alt_text: string }[];
  stored_variants: {
    id: number;
    sku: string;
    name: string;
    price: string;
    currency: string;
    offers: { id: number; supplier: string; stock: number; editable: boolean }[];
  }[];
}
