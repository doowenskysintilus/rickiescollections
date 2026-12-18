"use server";

import { redirect } from "next/navigation";

import { api, type ApiResult } from "@/services/api";

// Authorization is enforced by the API on every call; these actions only forward the form.
const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();
const id = (form: FormData, name: string) => Number(form.get(name));
const decimal = (form: FormData, name: string) => text(form, name).replace(",", ".");

function back(path: string, result: ApiResult<unknown>): never {
  redirect(`${path}?m=${result.ok ? "ok" : result.code}`);
}

const supplierPage = (form: FormData) => `/admin/fournisseurs/${id(form, "supplier_id")}`;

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

export async function requestReturn(form: FormData) {
  const path = `/account/orders/${encodeURIComponent(text(form, "number"))}`;
  const result = await api(`${path}/returns`, {
    method: "POST",
    body: {
      order_item_id: id(form, "order_item_id"),
      reason: text(form, "reason"),
      description: text(form, "description"),
      package_state: text(form, "package_state") || null,
    },
  });
  back(`/compte/commandes/${encodeURIComponent(text(form, "number"))}`, result);
}
