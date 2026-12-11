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

export async function setQuantity(form: FormData) {
  const result = await api(`/cart/items/${Number(form.get("variant_id"))}`, {
    method: "PUT",
    body: { quantity: Number(form.get("quantity")) },
  });
  redirect(result.ok ? "/panier" : `/panier?m=${result.code}`);
}
