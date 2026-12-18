"use server";

import { redirect } from "next/navigation";

import { api } from "@/services/api";

// Authorization and validation are enforced by the API on every call.
const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();
const amount = (form: FormData, name: string) => text(form, name).replace(",", ".") || null;
const whole = (form: FormData, name: string) => (text(form, name) ? Number(text(form, name)) : null);

/** Returns an error code so that the form keeps what was typed. */
export async function saveBundle(_previous: string, form: FormData): Promise<string> {
  const id = whole(form, "id");
  const result = await api<{ id?: number }>(id ? `/admin/bundles/${id}` : "/admin/bundles", {
    method: id ? "PUT" : "POST",
    body: JSON.parse(text(form, "payload")),
  });
  if (!result.ok) return result.code || "unknown";
  redirect(`/admin/ensembles/${id ?? result.data.id}?m=ok`);
}

export async function setBundleActive(form: FormData) {
  const id = Number(form.get("id"));
  const result = await api(`/admin/bundles/${id}/status`, {
    method: "PUT",
    body: { active: text(form, "active") === "true" },
  });
  redirect(`/admin/ensembles/${id}?m=${result.ok ? "ok" : result.code}`);
}

export async function savePackaging(form: FormData) {
  const supplier = Number(form.get("supplier_id"));
  const result = await api(`/admin/suppliers/${supplier}/packaging`, {
    method: "PUT",
    body: {
      ...Object.fromEntries(
        [
          "capability",
          "status",
          "evidence",
          "verified_on",
          "currency",
          "dimensions",
          "materials",
          "colors",
          "instructions",
        ].map((name) => [name, text(form, name)]),
      ),
      source_url: text(form, "source_url") || null,
      minimum_quantity: whole(form, "minimum_quantity"),
      production_days: whole(form, "production_days"),
      unit_price: amount(form, "unit_price"),
      setup_fee: amount(form, "setup_fee"),
      destination_countries: form.getAll("countries").map(String),
      product_types: form.getAll("product_types").map(String),
      api_supported: form.get("api_supported") === "on",
    },
  });
  const code = result.ok
    ? "ok"
    : result.code === "validation_error"
      ? "invalid_packaging"
      : result.code;
  redirect(`/admin/fournisseurs/${supplier}?m=${code}#emballage`);
}
