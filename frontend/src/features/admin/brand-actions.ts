"use server";

import { redirect } from "next/navigation";

import { slugify } from "@/lib/slug";
import { api, type ApiResult } from "@/services/api";

// Authorization is enforced by the API on every call; these actions only forward the form.
const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();
const id = (form: FormData, name: string) => Number(form.get(name));

function back(result: ApiResult<unknown>): never {
  const code = result.code === "validation_error" ? "invalid_brand" : result.code;
  redirect(`/admin/marques?m=${result.ok ? "ok" : code}`);
}

export async function createBrand(form: FormData) {
  const name = text(form, "name");
  const ours = text(form, "brand_type") === "OWN_BRAND";
  const supplier = id(form, "supplier_id");
  if (!ours && !supplier) redirect("/admin/marques?m=brand_supplier_required");
  back(
    await api("/admin/brands", {
      method: "POST",
      body: {
        name,
        slug: slugify(name),
        brand_type: ours ? "OWN_BRAND" : "THIRD_PARTY_BRAND",
        ...(ours ? {} : { supplier_id: supplier, countries: form.getAll("countries").map(String) }),
      },
    }),
  );
}

export async function changeBrandType(form: FormData) {
  back(
    await api(`/admin/brands/${id(form, "brand_id")}`, {
      method: "PATCH",
      body: { brand_type: text(form, "brand_type") },
    }),
  );
}

export async function requestAuthorization(form: FormData) {
  back(
    await api(`/admin/brands/${id(form, "brand_id")}/authorizations`, {
      method: "POST",
      body: { supplier_id: id(form, "supplier_id"), country_code: text(form, "country_code") },
    }),
  );
}

export async function reviewAuthorization(form: FormData) {
  back(
    await api(`/admin/authorizations/${id(form, "authorization_id")}`, {
      method: "PATCH",
      body: {
        status: text(form, "status"),
        evidence_reference: text(form, "evidence_reference") || null,
        expires_on: text(form, "expires_on") || null,
      },
    }),
  );
}
