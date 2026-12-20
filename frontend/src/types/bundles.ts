export interface BundleChoice {
  variant_id: number;
  title: string;
  name: string;
  options_en: Record<string, string>;
  slug: string;
  image_url: string | null;
  separate_price: string;
  in_stock: boolean;
  texture: string | null;
  length_inches: number | null;
  color: string | null;
  volume_ml: string | null;
  attributes: Partial<Record<string, string>>;
}

/** What a shopper sees. `physical` is true only when one supplier assembles a single parcel. */
export interface PublicBundle {
  id: number;
  title: string;
  slug: string;
  description: string;
  image_url: string | null;
  physical: boolean;
  currency: string;
  price: string | null;
  separate_price: string | null;
  price_varies: boolean;
  discount_percent: string | null;
  max_parcels: number;
  destinations: string[];
  in_stock: boolean;
  items: { label: string; quantity: number; choices: BundleChoice[] }[];
  packaging: {
    id: number;
    label: string;
    price: string;
    included: boolean;
    card: boolean;
    covers: string[];
  }[];
}

export const BUNDLE_TYPES = {
  MULTI_SUPPLIER_VIRTUAL_BUNDLE: "Lot virtuel (plusieurs fournisseurs)",
  SINGLE_SUPPLIER_PHYSICAL_BUNDLE: "Coffret physique (un fournisseur)",
  CUSTOMIZABLE_BUNDLE: "Personnalisable (choix du client)",
  GIFT_SET: "Ensemble cadeau",
  SUBSCRIPTION_BOX: "Box par abonnement (désactivée)",
} as const;
export type BundleType = keyof typeof BUNDLE_TYPES;

export const BUNDLE_STATUS = { DRAFT: "Brouillon", ACTIVE: "En vente", DISABLED: "Désactivé" };

export interface BundleRow {
  id: number;
  title: string;
  slug: string;
  bundle_type: BundleType;
  status: keyof typeof BUNDLE_STATUS;
  physical: boolean;
  items: number;
  gaps: string[];
}

export interface BundleDraft {
  title: string;
  slug: string;
  description: string;
  title_en?: string | null;
  description_en?: string | null;
  image_url: string | null;
  bundle_type: BundleType;
  assembly_supplier_id: number | null;
  currency: string;
  pricing: "FIXED" | "PERCENT_OFF";
  fixed_price: string | null;
  discount_percent: string;
  destination_countries: string[];
  items: { label: string; quantity: number; variant_ids: number[] }[];
  packaging: { option_id: number; label: string; price: string; included: boolean }[];
}

export interface Margin {
  country: string;
  error?: "component_unavailable" | "exchange_rate_missing" | "price_missing";
  currency: string;
  component_cost: string;
  supplier_shipping: string;
  packaging_cost: string;
  profitable: boolean;
  [figure: string]: string | boolean | undefined;
}

export interface AdminBundle extends BundleDraft {
  id: number;
  status: keyof typeof BUNDLE_STATUS;
  gaps: string[];
  margins: Margin[];
  preview: PublicBundle;
}

export const CAPABILITIES = {
  KIT_ASSEMBLY: "Assemblage de coffrets",
  MULTI_PRODUCT_KITTING: "Regroupement de plusieurs produits",
  BRANDED_GIFT_BOX: "Boîte cadeau à notre marque",
  CUSTOM_LOGO_PACKAGING: "Emballage avec logo",
  CUSTOM_OUTER_PACKAGING: "Colis extérieur personnalisé",
  THANK_YOU_CARDS: "Carte de remerciement",
  CUSTOM_INSERTS: "Encarts personnalisés",
  CUSTOM_POUCHES: "Pochettes personnalisées",
  PRODUCT_ENGRAVING: "Gravure",
  BLIND_DROPSHIPPING: "Expédition sans nom du fournisseur",
  CUSTOM_BOTTLE: "Flacon à notre marque",
  CUSTOM_CAP: "Bouchon personnalisé",
  CUSTOM_LABEL: "Étiquettes à notre marque",
  PACKAGING_STORAGE: "Stockage de nos emballages",
} as const;
export type Capability = keyof typeof CAPABILITIES;

export const PACKAGING_STATUS = {
  ADVERTISED: "Annoncé sur son site",
  CONFIRMED: "Confirmé par écrit",
  NOT_OFFERED: "Non proposé",
} as const;

export interface PackagingOption {
  id: number;
  supplier_id: number;
  supplier?: string;
  capability: Capability;
  status: keyof typeof PACKAGING_STATUS;
  source_url: string;
  evidence: string;
  verified_on: string;
  minimum_quantity: number | null;
  unit_price: string | null;
  setup_fee: string | null;
  currency: string;
  production_days: number | null;
  dimensions: string;
  materials: string;
  colors: string;
  destination_countries: string[];
  product_types: string[];
  api_supported: boolean;
  instructions: string;
}

export interface BundleChoices {
  variants: {
    id: number;
    title: string;
    product_type: string;
    price: string;
    currency: string;
    suppliers: string[];
  }[];
  packaging: PackagingOption[];
  suppliers: { id: number; name: string }[];
}
