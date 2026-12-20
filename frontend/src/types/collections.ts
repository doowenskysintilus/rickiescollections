import type { Product } from "@/types/catalog";

export type CollectionKind = "COLLECTION" | "LOOK";

export const COLLECTION_KINDS: Record<CollectionKind, string> = {
  COLLECTION: "Collection",
  LOOK: "Look",
};

/** A published collection or look: only its published products are counted and shown. */
export interface PublicCollection {
  id: number;
  kind: CollectionKind;
  title: string;
  slug: string;
  description: string;
  image_url: string | null;
  pieces: number;
  currency: string;
}

export interface CollectionPage extends PublicCollection {
  items: { label: string; product: Product }[];
}

export interface CollectionRow {
  id: number;
  kind: CollectionKind;
  title: string;
  slug: string;
  is_published: boolean;
  items: number;
  on_sale: number;
}

export interface CollectionDraft {
  kind: CollectionKind;
  title: string;
  slug: string;
  description: string;
  title_en?: string | null;
  description_en?: string | null;
  image_url: string | null;
  items: { product_id: number; label: string }[];
}

export interface StoredCollection extends CollectionDraft {
  id: number;
  is_published: boolean;
  items: { product_id: number; label: string; title: string; status: string }[];
}

/** What the admin product list gives for the piece picker. */
export interface ProductChoice {
  id: number;
  title: string;
  status: string;
  brand: string;
  image: string | null;
}
