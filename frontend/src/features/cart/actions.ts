"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { CART, LONG_OPTIONS } from "@/lib/cookies";
import { api } from "@/services/api";
import type { Cart } from "@/types/shop";

export async function addToCart(form: FormData) {
  const result = await api<Cart>("/cart/items", {
    method: "POST",
    body: { variant_id: Number(form.get("variant_id")), quantity: 1 },
  });
  if (!result.ok) redirect(`/panier?m=${result.code}`);
  if (result.data.token) (await cookies()).set(CART, result.data.token, LONG_OPTIONS);
  redirect("/panier");
}

/** The chosen pieces of a look, as separate lines: all are added or none. */
export async function addLookToCart(form: FormData) {
  const result = await api<Cart>("/cart/items/batch", {
    method: "POST",
    body: { variant_ids: form.getAll("variant_ids").map(Number) },
  });
  if (!result.ok) {
    redirect(`/collections/${encodeURIComponent(String(form.get("slug")))}?m=${result.code}`);
  }
  if (result.data.token) (await cookies()).set(CART, result.data.token, LONG_OPTIONS);
  redirect("/panier");
}

export async function setQuantity(form: FormData) {
  const result = await api(`/cart/items/${Number(form.get("variant_id"))}`, {
    method: "PUT",
    body: { quantity: Number(form.get("quantity")) },
  });
  redirect(result.ok ? "/panier" : `/panier?m=${result.code}`);
}

export async function addBundleToCart(form: FormData) {
  const result = await api<Cart>("/cart/bundles", {
    method: "POST",
    body: {
      bundle_id: Number(form.get("bundle_id")),
      variant_ids: form.getAll("variant_ids").map(Number),
      packaging_ids: form.getAll("packaging_ids").map(Number),
      gift_message: String(form.get("gift_message") ?? "").trim(),
    },
  });
  if (!result.ok) {
    redirect(`/ensembles/${encodeURIComponent(String(form.get("slug")))}?m=${result.code}`);
  }
  if (result.data.token) (await cookies()).set(CART, result.data.token, LONG_OPTIONS);
  redirect("/panier");
}

export async function setBundleQuantity(form: FormData) {
  const result = await api(`/cart/bundles/${Number(form.get("line_id"))}`, {
    method: "PUT",
    body: { quantity: Number(form.get("quantity")) },
  });
  redirect(result.ok ? "/panier" : `/panier?m=${result.code}`);
}
