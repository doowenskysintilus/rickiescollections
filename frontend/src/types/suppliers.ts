import type { Capability } from "@/types/bundles";
import type { PRODUCT_TYPES } from "@/types/catalog";

// The team's decision. Label, then badge tone.
export const VERIFICATION = {
  NOT_VERIFIED: ["Non vérifié", "badge-neutre"],
  UNDER_REVIEW: ["Vérification en cours", "badge-alerte"],
  VERIFIED: ["Vérifié", "badge-succes"],
  API_AVAILABLE: ["Vérifié, API documentée", "badge-succes"],
  MANUAL_INTEGRATION: ["Vérifié, gestion à la main", "badge-succes"],
  INACTIVE: ["Inactif", "badge-neutre"],
  REJECTED: ["Refusé", "badge-danger"],
} as const;

// Empty: not known.
export interface SupplierProfile {
  website: string;
  country: string;
  warehouses: string;
  delivery_countries: string[];
  brands: string;
  product_types: (keyof typeof PRODUCT_TYPES)[];
  handling_time: string;
  shipping_time: string;
  shipping_fees: string;
  dropshipping_policy: string;
  access_fees: string;
  api_docs_url: string;
  api_authentication: string;
  api_limits: string;
  notes: string;
  read_on: string | null;
  evidence: string;
  reviewed_on: string | null;
}

export interface SupplierCard {
  delivery_countries: string[];
  branding: { capability: Capability; status: "ADVERTISED" | "CONFIRMED" }[];
  id: number;
  name: string;
  code: string;
  adapter_key: string;
  is_active: boolean;
  integration: "IMPLEMENTED" | "WAITING_FOR_SUPPLIER_ACCESS" | "MANUAL_ONLY";
  state:
    | "WAITING_FOR_ACCESS"
    | "WAITING_FOR_DOCUMENTATION"
    | "CONFIGURED"
    | "CONNECTED"
    | "TESTED"
    | "ACTIVE"
    | "MANUAL_MODE"
    | "DISABLED";
  cosmetics: boolean;
  jewelry: boolean;
  verification: keyof typeof VERIFICATION;
  product_types: string[];
  website: string;
  mode: "AUTOMATIC" | "MANUAL_MODE";
  capabilities: string[];
  credentials: "CONFIGURED" | "MISSING" | "NOT_APPLICABLE";
  credential_names: string[];
  connection: "CONNECTED" | "FAILED" | "NEVER_TESTED";
  last_sync_at: string | null;
  last_sync_error: string | null;
  products_imported: number;
  products_active: number;
  pending_orders: number;
  failed_orders: number;
  tracked_orders: number;
}

export interface SupplierDetail extends SupplierCard {
  logs: { operation: string; succeeded: boolean; message: string; items: number; at: string }[];
  profile: SupplierProfile | null;
  return_policy: {
    refund_conditions: string;
    replacement_conditions: string;
    return_shipping: string;
    required_evidence: string;
    defect_claim_days: number | null;
    wrong_item_claim_days: number | null;
    lost_parcel_claim_days: number | null;
    change_of_mind_days: number | null;
    source_url: string;
  } | null;
}

export interface SupplierItem {
  id: number;
  sku: string;
  external_id: string;
  title: string;
  option: string;
  material_claim: string;
  cost: string | null;
  currency: string | null;
  in_stock: boolean | null;
  imported: boolean;
  status: "PENDING_VERIFICATION" | "DOCUMENTATION_RECEIVED" | "VERIFIED" | "REJECTED";
  missing_evidence: string[];
  documents: { kind: string; reference: string }[];
}

export type MarketCode = "US" | "CA" | "EU";

export interface CosmeticProfile {
  inci: string;
  manufacturer: string;
  country_of_manufacture: string;
  batch_number: string;
  expires_on: string | null;
  period_after_opening_months: number | null;
  responsible_person: string;
  labeling: string;
  claims: string;
  restricted_shipping: boolean;
  handling_notes: string;
}

export interface CosmeticItem {
  id: number;
  sku: string;
  title: string;
  profile: CosmeticProfile | null;
  gaps: string[];
  documents: { kind: string; reference: string; issued_on: string | null }[];
  markets: Record<
    MarketCode,
    { status: "PENDING_REVIEW" | "APPROVED" | "REJECTED"; notes: string; missing: string[] }
  >;
  eligibility: string[];
}

export interface SupplierShipping {
  published: boolean;
  destinations: string[];
  CA: boolean | null;
  US: boolean | null;
}
