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
      slug: text(form, "slug"),
      price: decimal(form, "price"),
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
    },
  });
  back(`/compte/commandes/${encodeURIComponent(text(form, "number"))}`, result);
}
