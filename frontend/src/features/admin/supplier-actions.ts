"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import { slugify } from "@/lib/slug";
import { api, type ApiResult } from "@/services/api";

// Authorization is enforced by the API on every call; these actions only forward the form.
const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();
const id = (form: FormData, name: string) => Number(form.get(name));
const decimal = (form: FormData, name: string) => text(form, name).replace(",", ".");

function back(path: string, result: ApiResult<unknown>): never {
  redirect(`${path}?m=${result.ok ? "ok" : result.code}`);
}

const supplierPage = (form: FormData) => `/admin/fournisseurs/${id(form, "supplier_id")}`;

/** Same, with a message about the supplier rather than the generic one. */
function backToSupplier(form: FormData, result: ApiResult<unknown>): never {
  const invalid = !result.ok && result.code === "validation_error";
  back(supplierPage(form), invalid ? { ...result, code: "invalid_supplier" } : result);
}

export async function createSupplier(form: FormData) {
  const name = text(form, "name");
  const code = slugify(name).slice(0, 50).replace(/-+$/, "");
  const result = await api<{ id: number }>("/admin/suppliers", {
    method: "POST",
    // Off until someone has checked it. "manuel": no integration, everything is done by hand.
    body: { name, code, adapter_key: "manuel", is_active: false },
  });
  if (!result.ok) back("/admin/fournisseurs", result);
  redirect(`/admin/fournisseurs/${result.data.id}?m=ok`);
}

export async function saveSupplierProfile(form: FormData) {
  const fields = [
    "website",
    "warehouses",
    "brands",
    "handling_time",
    "shipping_time",
    "shipping_fees",
    "dropshipping_policy",
    "access_fees",
    "api_docs_url",
    "api_authentication",
    "api_limits",
    "notes",
  ];
  const result = await api(`/admin/suppliers/${id(form, "supplier_id")}/profile`, {
    method: "PUT",
    body: {
      ...Object.fromEntries(fields.map((name) => [name, text(form, name)])),
      country: text(form, "country").toUpperCase(),
      delivery_countries: text(form, "delivery_countries")
        .toUpperCase()
        .split(/[\s,;]+/)
        .filter(Boolean),
      product_types: form.getAll("product_types").map(String),
      read_on: text(form, "read_on") || null,
    },
  });
  backToSupplier(form, result);
}

export async function reviewSupplier(form: FormData) {
  const result = await api(`/admin/suppliers/${id(form, "supplier_id")}/review`, {
    method: "PUT",
    body: { status: text(form, "status"), evidence: text(form, "evidence") },
  });
  backToSupplier(form, result);
}

export async function saveReturnPolicy(form: FormData) {
  const days = [
    "defect_claim_days",
    "wrong_item_claim_days",
    "lost_parcel_claim_days",
    "change_of_mind_days",
  ];
  const texts = [
    "refund_conditions",
    "replacement_conditions",
    "return_shipping",
    "required_evidence",
    "source_url",
  ];
  const result = await api(`/admin/suppliers/${id(form, "supplier_id")}/return-policy`, {
    method: "PUT",
    body: {
      ...Object.fromEntries(days.map((name) => [name, text(form, name) || null])),
      ...Object.fromEntries(texts.map((name) => [name, text(form, name)])),
    },
  });
  backToSupplier(form, result);
}

export async function testConnection(form: FormData) {
  const result = await api<{ connected: boolean }>(
    `/admin/suppliers/${id(form, "supplier_id")}/test-connection`,
    { method: "POST" },
  );
  const failed = result.ok && !result.data.connected;
  back(supplierPage(form), failed ? { ...result, ok: false, code: "supplier_error" } : result);
}

export async function syncCatalog(form: FormData) {
  const result = await api(`/admin/suppliers/${id(form, "supplier_id")}/sync`, { method: "POST" });
  back(supplierPage(form), result);
}

export async function setSupplierActive(form: FormData) {
  const result = await api(`/admin/suppliers/${id(form, "supplier_id")}`, {
    method: "PATCH",
    body: { is_active: text(form, "is_active") === "true" },
  });
  back(supplierPage(form), result);
}

export async function saveCredentials(form: FormData) {
  const values: Record<string, string> = {};
  for (const [key, value] of form.entries()) {
    if (key.startsWith("secret_") && value) values[key.slice(7)] = String(value);
  }
  const result = await api(`/admin/suppliers/${id(form, "supplier_id")}/credentials`, {
    method: "PUT",
    body: { values },
  });
  back(supplierPage(form), result);
}

export async function revokeCredentials(form: FormData) {
  const result = await api(`/admin/suppliers/${id(form, "supplier_id")}/credentials`, {
    method: "DELETE",
  });
  back(supplierPage(form), result);
}

export interface FileReport {
  code: string;
  items?: number;
  created?: number;
  error_count?: number;
  errors?: { line: number; code: string; value: string }[];
}

/** Returns the report so that each refused line can be shown next to the form. */
export async function importPriceFile(
  _previous: FileReport | null,
  form: FormData,
): Promise<FileReport> {
  const file = form.get("file");
  if (!(file instanceof File) || file.size === 0) return { code: "no_file" };
  if (file.size > 5 * 1024 * 1024) return { code: "price_file_too_large" };
  const body = new FormData();
  body.set("file", file);
  body.set("currency", text(form, "currency"));
  body.set("complete", String(form.get("complete") === "on"));
  const supplier = id(form, "supplier_id");
  const result = await api<FileReport>(`/admin/suppliers/${supplier}/file`, {
    method: "POST",
    body,
  });
  if (!result.ok) return { code: result.code || "unknown" };
  revalidatePath(`/admin/fournisseurs/${supplier}`);
  return { ...result.data, code: result.data.error_count ? "file_refused" : "ok" };
}

export async function addProduct(form: FormData) {
  const item = Object.fromEntries(
    ["sku", "product_id", "title", "option_label", "currency", "material_claim", "finish"].map(
      (name) => [name, text(form, name)],
    ),
  );
  const result = await api(`/admin/suppliers/${id(form, "supplier_id")}/products`, {
    method: "POST",
    body: { items: [{ ...item, cost: decimal(form, "cost") }] },
  });
  back(supplierPage(form), result);
}

export async function importProduct(form: FormData) {
  const image = text(form, "image_url");
  const result = await api(`/admin/suppliers/${id(form, "supplier_id")}/imports`, {
    method: "POST",
    body: {
      external_id: text(form, "external_id"),
      brand_id: id(form, "brand_id"),
      category_id: id(form, "category_id"),
      product_type: text(form, "product_type") || "JEWELRY",
      // Empty: the API takes them from the supplier's data.
      slug: text(form, "slug") || null,
      price: decimal(form, "price") || null,
      shipping_cost: decimal(form, "shipping_cost"),
      destination_countries: form.getAll("countries").map(String),
      stock_when_available: id(form, "stock"),
      image_urls: image ? [image] : [],
    },
  });
  back(supplierPage(form), result);
}

export async function addDocument(form: FormData) {
  const result = await api(`/admin/supplier-products/${id(form, "item_id")}/documents`, {
    method: "POST",
    body: {
      kind: text(form, "kind"),
      reference: text(form, "reference"),
      batch_reference: text(form, "batch_reference") || null,
    },
  });
  back(supplierPage(form), result);
}

export async function reviewQuality(form: FormData) {
  const result = await api(`/admin/supplier-products/${id(form, "item_id")}/verification`, {
    method: "PUT",
    body: { status: text(form, "status") },
  });
  back(supplierPage(form), result);
}

export async function saveCosmeticProfile(form: FormData) {
  const months = text(form, "period_after_opening_months");
  const body = {
    ...Object.fromEntries(
      [
        "inci",
        "manufacturer",
        "batch_number",
        "responsible_person",
        "labeling",
        "claims",
        "handling_notes",
      ].map((name) => [name, text(form, name)]),
    ),
    country_of_manufacture: text(form, "country_of_manufacture").toUpperCase(),
    expires_on: text(form, "expires_on") || null,
    period_after_opening_months: months ? Number(months) : null,
    restricted_shipping: form.get("restricted_shipping") === "on",
  };
  const result = await api(`/admin/supplier-products/${id(form, "item_id")}/cosmetic-profile`, {
    method: "PUT",
    body,
  });
  back(supplierPage(form), result);
}

export async function addCosmeticDocument(form: FormData) {
  const result = await api(`/admin/supplier-products/${id(form, "item_id")}/cosmetic-documents`, {
    method: "POST",
    body: {
      kind: text(form, "kind"),
      reference: text(form, "reference"),
      issued_on: text(form, "issued_on") || null,
    },
  });
  back(supplierPage(form), result);
}

export async function reviewMarket(form: FormData) {
  const result = await api(`/admin/supplier-products/${id(form, "item_id")}/market-review`, {
    method: "PUT",
    body: {
      market: text(form, "market"),
      status: text(form, "status"),
      notes: text(form, "notes"),
    },
  });
  back(supplierPage(form), result);
}

export async function orderAction(form: FormData) {
  const action = text(form, "action");
  const allowed = ["retry", "reconcile", "cancel", "submission", "tracking"];
  if (!allowed.includes(action)) redirect("/admin/commandes");
  const body =
    action === "submission"
      ? { external_order_id: text(form, "external_order_id") }
      : action === "tracking"
        ? {
            carrier: text(form, "carrier"),
            tracking_number: text(form, "tracking_number"),
            delivered: form.get("delivered") === "on",
          }
        : undefined;
  const result = await api(`/admin/supplier-orders/${id(form, "part_id")}/${action}`, {
    method: "POST",
    body,
  });
  back("/admin/commandes", result);
}

export async function reviewReturn(form: FormData) {
  const resolution = text(form, "resolution");
  const result = await api(`/admin/returns/${id(form, "return_id")}`, {
    method: "PATCH",
    body: resolution ? { status: "APPROVED", resolution } : { status: "REJECTED" },
  });
  back("/admin/commandes", result);
}

export async function setReturnParcel(form: FormData) {
  const label = text(form, "label_url");
  const result = await api(`/admin/returns/${id(form, "return_id")}/parcel`, {
    method: "PUT",
    body: {
      carrier: text(form, "carrier"),
      tracking_number: text(form, "tracking_number"),
      label_url: label || null,
      received: form.get("received") === "on",
    },
  });
  back("/admin/commandes", result);
}

export async function refundReturn(form: FormData) {
  const result = await api(`/admin/returns/${id(form, "return_id")}/refund`, { method: "POST" });
  back("/admin/commandes", result);
}

export async function requestReturn(form: FormData) {
  const path = `/account/orders/${encodeURIComponent(text(form, "number"))}`;
  const result = await api(`${path}/returns`, {
    method: "POST",
    body: {
      order_item_id: id(form, "order_item_id"),
      reason: text(form, "reason"),
      description: text(form, "description"),
      package_state: text(form, "package_state") || null,
      exchange_variant_id: Number(form.get("exchange_variant_id")) || null,
    },
  });
  back(`/compte/commandes/${encodeURIComponent(text(form, "number"))}`, result);
}

export interface CatalogReport {
  code: string;
  sent?: string; // kept in the field: React empties a form after its action
  lists?: Record<string, string[]>;
}

/** Syncee product IDs, one per line or separated by commas; returns Syncee's answer per ID. */
export async function addToCatalog(
  _previous: CatalogReport | null,
  form: FormData,
): Promise<CatalogReport> {
  const sent = text(form, "product_ids");
  const ids = [...new Set(sent.split(/[\s,;]+/).filter(Boolean))];
  if (ids.length === 0) return { code: "no_product_ids" };
  if (ids.length > 250) return { code: "too_many_product_ids", sent };
  const result = await api<Record<string, string[]>>(
    `/admin/suppliers/${id(form, "supplier_id")}/catalog`,
    { method: "POST", body: { product_ids: ids } },
  );
  if (!result.ok) {
    const code = result.code === "validation_error" ? "invalid_product_ids" : result.code;
    return { code: code || "unknown", sent };
  }
  return { code: "ok", lists: result.data };
}