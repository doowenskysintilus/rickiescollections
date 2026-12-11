export interface SupplierCard {
  id: number;
  name: string;
  code: string;
  is_active: boolean;
  integration: "IMPLEMENTED" | "WAITING_FOR_SUPPLIER_ACCESS" | "MANUAL_ONLY";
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
  return_policy: {
    refund_conditions: string;
    replacement_conditions: string;
    defect_claim_days: number | null;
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
