"use server";

import { redirect } from "next/navigation";

import { slugify } from "@/lib/slug";
import { api, type ApiResult } from "@/services/api";
import { COMPOSITION_ROWS } from "@/types/fashion";

// Authorization is enforced by the API on every call; these actions only forward the form.
const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();
const id = (form: FormData, name: string) => Number(form.get(name));
const decimal = (form: FormData, name: string) => text(form, name).replace(",", ".");

const productPage = (form: FormData) => `/admin/produits/${id(form, "product_id")}`;

function back(path: string, result: ApiResult<unknown>): never {
  redirect(`${path}?m=${result.ok ? "ok" : result.code}`);
}

export async function createProduct(form: FormData) {
  // Back to the form, still filled from the product page when there was one.
  const lien = text(form, "lien");
  const fail = (result: ApiResult<unknown>): never =>
    redirect(
      `/admin/produits/nouveau?${new URLSearchParams({ m: result.ok ? "ok" : result.code, ...(lien ? { lien } : {}) })}`,
    );

  let brandId = id(form, "brand_id");
  const brandName = text(form, "new_brand");
  if (brandName) {
    const brand = await api<{ id: number }>("/admin/brands", {
      method: "POST",
      body: {
        name: brandName,
        slug: slugify(brandName),
        // Ours only when said so: an existing brand needs a resale authorization.
        brand_type: text(form, "brand_type") === "OWN_BRAND" ? "OWN_BRAND" : "THIRD_PARTY_BRAND",
      },
    });
    if (!brand.ok) fail(brand);
    brandId = brand.data.id;
  }

  let categoryId = id(form, "category_id");
  const categoryName = text(form, "new_category");
  if (categoryName) {
    const category = await api<{ id: number }>("/admin/categories", {
      method: "POST",
      body: { name: categoryName, slug: slugify(categoryName) },
    });
    if (!category.ok) fail(category);
    categoryId = category.data.id;
  }

  const title = text(form, "title");
  const slug = slugify(title);
  const result = await api<{ id: number }>("/admin/products", {
    method: "POST",
    body: {
      brand_id: brandId,
      category_id: categoryId,
      title,
      slug,
      description: text(form, "description"),
      title_en: text(form, "title_en") || null,
      description_en: text(form, "description_en") || null,
      product_type: text(form, "product_type"),
      // Photos read from a product page and kept by the operator.
      images: form.getAll("image_urls").map((url) => ({ url: String(url), alt_text: title })),
      variants: [
        {
          sku: text(form, "sku") || `${slug.slice(0, 60)}-${Date.now().toString(36)}`,
          name: text(form, "variant_name") || "Modèle unique",
          price: decimal(form, "price"),
          currency: text(form, "currency"),
        },
      ],
    },
  });
  if (!result.ok) fail(result);
  redirect(`/admin/produits/${result.data.id}?m=ok`);
}

export async function editProduct(form: FormData) {
  const result = await api(`/admin/products/${id(form, "product_id")}`, {
    method: "PATCH",
    body: {
      title: text(form, "title"),
      description: text(form, "description"),
      title_en: text(form, "title_en"),
      description_en: text(form, "description_en"),
    },
  });
  back(productPage(form), result);
}

export async function editVariant(form: FormData) {
  const result = await api(`/admin/variants/${id(form, "variant_id")}`, {
    method: "PATCH",
    body: {
      name: text(form, "name"),
      price: decimal(form, "price"),
      other_price: decimal(form, "other_price") || null,
      volume_ml: decimal(form, "volume_ml") || null,
      gtin: text(form, "gtin").replace(/\s/g, "") || null,
      // Sent as typed: the API refuses what is not a whole number instead of losing it.
      weight_g: text(form, "weight_g") || null,
      length_mm: text(form, "length_mm") || null,
      width_mm: text(form, "width_mm") || null,
      height_mm: text(form, "height_mm") || null,
      color: text(form, "color") || null,
      length_inches: text(form, "length_inches") || null,
      attributes: { size: text(form, "size"), width: text(form, "width") }, // empty removes it
    },
  });
  if (result.code === "validation_error") redirect(`${productPage(form)}?m=invalid_variant`);
  back(productPage(form), result);
}

/** The combinations ticked in the generator; the API creates all of them or none. */
export async function generateVariants(form: FormData) {
  let variants: unknown;
  try {
    variants = JSON.parse(text(form, "variants"));
  } catch {
    redirect(`${productPage(form)}?m=invalid_variant`);
  }
  if (!Array.isArray(variants) || variants.length === 0) {
    redirect(`${productPage(form)}?m=no_combination`);
  }
  const result = await api(`/admin/products/${id(form, "product_id")}/variants/batch`, {
    method: "POST",
    body: { variants },
  });
  if (result.code === "validation_error") redirect(`${productPage(form)}?m=invalid_variant`);
  back(productPage(form), result);
}

export async function setMediaColor(form: FormData) {
  const result = await api(
    `/admin/products/${id(form, "product_id")}/media/${id(form, "media_id")}/color`,
    { method: "PUT", body: { color: text(form, "color") || null } },
  );
  back(productPage(form), result);
}

export async function saveEnglish(form: FormData) {
  const texts: Record<string, string> = {};
  for (let i = 0; form.has(`fr_${i}`); i++) {
    texts[JSON.parse(String(form.get(`fr_${i}`)))] = text(form, `en_${i}`);
  }
  const result = await api(`/admin/products/${id(form, "product_id")}/english`, {
    method: "PUT",
    body: { texts, category: form.has("category_en") ? text(form, "category_en") : null },
  });
  back(productPage(form), result);
}

export async function saveFragrance(form: FormData) {
  const notes = (name: string) =>
    text(form, name)
      .split(",")
      .map((note) => note.trim())
      .filter(Boolean);
  const result = await api(`/admin/products/${id(form, "product_id")}/fragrance`, {
    method: "PUT",
    body: {
      audience: text(form, "audience") || null,
      concentration: text(form, "concentration") || null,
      family: text(form, "family") || null,
      intensity: text(form, "intensity") || null,
      top_notes: notes("top_notes"),
      heart_notes: notes("heart_notes"),
      base_notes: notes("base_notes"),
      occasions: form.getAll("occasions").map(String),
      seasons: form.getAll("seasons").map(String),
    },
  });
  back(productPage(form), result);
}

export async function saveFashion(form: FormData) {
  const optional = (name: string) => text(form, name) || null;
  const count = (name: string) => (text(form, name) === "" ? null : Number(text(form, name)));
  const composition = Array.from({ length: COMPOSITION_ROWS }, (_, i) => ({
    part: text(form, `part_${i}`),
    material: text(form, `material_${i}`),
    percent: count(`percent_${i}`),
  })).filter((line) => line.material);
  const bag = form.has("closure");
  const result = await api(`/admin/products/${id(form, "product_id")}/fashion`, {
    method: "PUT",
    body: {
      audience: optional("audience"),
      composition,
      source: optional("source"),
      origin_country: optional("origin_country")?.toUpperCase() ?? null,
      care: text(form, "care"),
      fit: optional("fit"),
      size_system: optional("size_system"),
      seasons: form.getAll("seasons").map(String),
      ...(bag && {
        closure: optional("closure"),
        compartments: count("compartments"),
        strap_drop_mm: count("strap_drop_mm"),
      }),
    },
  });
  back(
    productPage(form),
    !result.ok && result.code === "validation_error"
      ? { ...result, code: "invalid_fashion" }
      : result,
  );
}

export async function saveShippingReview(form: FormData) {
  // "Non communiqué" stays null: never read as a yes or a no.
  const answer = (name: string) => (text(form, name) === "" ? null : text(form, name) === "true");
  const list = (name: string) =>
    text(form, name)
      .split(/[,\n]/)
      .map((entry) => entry.trim())
      .filter(Boolean);
  const result = await api(`/admin/supplier-products/${id(form, "supplier_product_id")}/shipping`, {
    method: "PUT",
    body: {
      status: text(form, "status"),
      transport_class: text(form, "transport_class"),
      contains_alcohol: answer("contains_alcohol"),
      safety_sheet: text(form, "safety_sheet"),
      air_allowed: answer("air_allowed"),
      carriers: list("carriers"),
      carrier_restrictions: text(form, "carrier_restrictions"),
      countries: form.getAll("countries").map(String),
      excluded_regions: list("excluded_regions"),
      packaging: text(form, "packaging"),
      documents: text(form, "documents"),
      customs_restrictions: text(form, "customs_restrictions"),
      evidence: text(form, "evidence"),
    },
  });
  back(productPage(form), result);
}

export async function addVariant(form: FormData) {
  const result = await api(`/admin/products/${id(form, "product_id")}/variants`, {
    method: "POST",
    body: {
      sku: text(form, "sku") || `p${id(form, "product_id")}-${Date.now().toString(36)}`,
      name: text(form, "name"),
      price: decimal(form, "price"),
      currency: text(form, "currency"),
    },
  });
  back(productPage(form), result);
}

export async function removeVariant(form: FormData) {
  const result = await api(`/admin/variants/${id(form, "variant_id")}`, { method: "DELETE" });
  back(productPage(form), result);
}

export async function editStock(form: FormData) {
  const result = await api(`/admin/offers/${id(form, "offer_id")}`, {
    method: "PATCH",
    body: { stock_quantity: id(form, "stock") },
  });
  back(productPage(form), result);
}

export async function uploadMedia(form: FormData) {
  const files = form
    .getAll("files")
    .filter((file): file is File => file instanceof File && file.size > 0);
  let result: ApiResult<unknown> = { ok: false, status: 422, code: "no_file", data: null };
  for (const file of files) {
    const body = new FormData();
    body.set("file", file);
    body.set("alt_text", text(form, "alt_text"));
    body.set("alt_text_en", text(form, "alt_text_en"));
    result = await api(`/admin/products/${id(form, "product_id")}/media`, {
      method: "POST",
      body,
    });
    if (!result.ok) break;
  }
  back(productPage(form), result);
}

export async function removeMedia(form: FormData) {
  const result = await api(
    `/admin/products/${id(form, "product_id")}/media/${id(form, "media_id")}`,
    { method: "DELETE" },
  );
  back(productPage(form), result);
}

export async function makeFirstMedia(form: FormData) {
  const result = await api(
    `/admin/products/${id(form, "product_id")}/media/${id(form, "media_id")}/first`,
    { method: "PUT" },
  );
  back(productPage(form), result);
}

export async function addStock(form: FormData) {
  let supplierId = id(form, "supplier_id");
  if (!supplierId) {
    // "My own stock" is a supplier without integration: orders are handled by hand.
    const list = await api<{ items: { id: number; code: string }[] }>("/admin/suppliers");
    if (!list.ok) back(productPage(form), list);
    supplierId = list.data.items.find((s) => s.code === "mon-stock")?.id ?? 0;
    if (!supplierId) {
      const created = await api<{ id: number }>("/admin/suppliers", {
        method: "POST",
        body: { name: "Mon stock", code: "mon-stock", adapter_key: "manuel" },
      });
      if (!created.ok) back(productPage(form), created);
      supplierId = created.data.id;
    }
  }
  const result = await api(`/admin/variants/${id(form, "variant_id")}/offers`, {
    method: "POST",
    body: {
      supplier_id: supplierId,
      supplier_sku: text(form, "sku"),
      cost: decimal(form, "cost"),
      shipping_cost: decimal(form, "shipping_cost") || "0",
      currency: text(form, "currency"),
      stock_quantity: id(form, "stock"),
      destination_countries: form.getAll("countries").map(String),
    },
  });
  back(productPage(form), result);
}

export async function setPublication(form: FormData) {
  const action = text(form, "action") === "publish" ? "publish" : "archive";
  const result = await api(`/admin/products/${id(form, "product_id")}/${action}`, {
    method: "POST",
  });
  back(productPage(form), result);
}

export async function setReviewVisibility(form: FormData) {
  const result = await api(`/admin/reviews/${id(form, "review_id")}/visibility`, {
    method: "PUT",
    body: { visible: text(form, "visible") === "true" },
  });
  back("/admin/avis", result);
}
